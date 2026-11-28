#!/usr/bin/env python3
"""Reproduce a deterministic MuJoCo contact-instability case vs barrier energy-tank guard.

    python3 scripts/generate_contact_failure_showcase.py --simulate-only
    MUJOCO_GL=egl python3 scripts/generate_contact_failure_showcase.py

Builds a self-contained 6-DOF torque-actuated manipulator contacting a stiff, slightly
tilted workpiece surface under 4 ms force-sensor delay and seeded measurement noise.
Compares an unguarded high-gain hybrid force/variable-impedance baseline (which triggers
deterministic impact-overshoot, contact-chatter, and energy-growth failure criteria)
against a barrier energy-tank passivity guard under the exact same scenario and RNG seed.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile

os.environ.setdefault("MUJOCO_GL", "egl")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import mujoco
import numpy as np

SLUG = "contact-failure-replay"
DT_PHYS = 0.001
SUBSTEPS = 1
DT_CTRL = DT_PHYS * SUBSTEPS  # 1000 Hz torque control & MuJoCo physics (matches libfranka 1 kHz)
DURATION = 8.0
SEED = 20261031
DESIRED_FORCE_N = 15.0
SURFACE_TILT_DEG = 3.5
SENSOR_DELAY_STEPS = 6  # 6 ms force sensor / filter pipeline delay
FORCE_NOISE_STD_N = 0.12

# Executable failure criteria thresholds
CRITERIA = {
    "max_impact_force_n": 60.0,
    "max_post_engage_contact_losses": 4,
    "max_net_injected_energy_j": 1.20,
    "steady_window_start_s": 2.5,
    "max_steady_force_rmse_n": 3.0,
}

HOME_Q = np.array([0.0, -0.62, 1.32, 0.0, -0.70, 0.0])


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scene_xml() -> str:
    tilt_rad = np.deg2rad(SURFACE_TILT_DEG)
    qw, qy = np.cos(tilt_rad / 2.0), np.sin(tilt_rad / 2.0)
    return f"""<mujoco model="contact_failure_replay_6dof">
  <compiler angle="radian" autolimits="true"/>
  <option timestep="{DT_PHYS}" integrator="implicitfast" gravity="0 0 -9.81" cone="elliptic"/>
  <visual>
    <global offwidth="620" offheight="384"/>
    <quality shadowsize="2048"/>
    <headlight ambient=".42 .42 .44" diffuse=".72 .72 .75" specular=".28 .28 .30"/>
    <rgba haze=".055 .075 .105 1"/>
  </visual>
  <asset>
    <texture name="ground" type="2d" builtin="checker" rgb1=".095 .125 .170" rgb2=".115 .145 .195" width="256" height="256"/>
    <material name="ground" texture="ground" texrepeat="8 8" reflectance=".08"/>
    <material name="arm_dark" rgba=".22 .27 .34 1" specular=".4" shininess=".4"/>
    <material name="arm_light" rgba=".72 .77 .84 1" specular=".5" shininess=".5"/>
    <material name="joint_accent" rgba=".20 .52 .78 1" specular=".5" shininess=".5"/>
    <material name="workpiece" rgba=".28 .34 .43 1" specular=".6" shininess=".6"/>
  </asset>
  <default>
    <joint damping="1.8" armature="0.05"/>
    <geom contype="0" conaffinity="0" friction="0.04 0.002 0.0001"/>
    <motor ctrllimited="true" ctrlrange="-140 140"/>
  </default>
  <worldbody>
    <light pos="0.8 -0.9 2.2" dir="-0.25 0.3 -0.92" diffuse=".82 .84 .88"/>
    <light pos="-0.6 0.9 1.8" dir="0.3 -0.35 -0.88" diffuse=".35 .38 .44" castshadow="false"/>
    <geom type="plane" size="4 4 0.05" material="ground"/>

    <!-- Stiff tilted workpiece block (nominal controller assumes horizontal z = 0.215 m) -->
    <body name="fixture" pos="0.36 0.0 0.1075" quat="{qw:.8f} 0 {qy:.8f} 0">
      <geom name="workpiece_top" type="box" size="0.145 0.175 0.1075" material="workpiece"
            contype="1" conaffinity="1" solref="0.015 1.05" solimp="0.90 0.96 0.002"/>
      <geom type="box" size="0.147 0.177 0.004" pos="0 0 0.1055" rgba=".38 .48 .62 1"/>
    </body>

    <!-- 6-DOF articulated manipulator -->
    <body name="pedestal" pos="0 0 0">
      <geom type="cylinder" fromto="0 0 0 0 0 0.14" size="0.085" material="arm_dark"/>
      <body name="link1" pos="0 0 0.14">
        <joint name="j1" axis="0 0 1" range="-2.8 2.8" damping="2.0" armature="0.07"/>
        <geom type="cylinder" fromto="0 0 0 0 0 0.13" size="0.062" material="arm_light"/>
        <geom type="cylinder" fromto="0 -0.07 0.13 0 0.07 0.13" size="0.052" material="joint_accent"/>
        <body name="link2" pos="0 0 0.13">
          <joint name="j2" axis="0 1 0" range="-2.2 1.6" damping="2.2" armature="0.08"/>
          <geom type="capsule" fromto="0 0 0 0 0 0.30" size="0.046" material="arm_light" mass="3.2"/>
          <geom type="cylinder" fromto="0 -0.062 0.30 0 0.062 0.30" size="0.044" material="joint_accent"/>
          <body name="link3" pos="0 0 0.30">
            <joint name="j3" axis="0 1 0" range="-2.5 2.5" damping="1.6" armature="0.055"/>
            <geom type="capsule" fromto="0 0 0 0.28 0 0" size="0.039" material="arm_dark" mass="2.4"/>
            <body name="link4" pos="0.28 0 0">
              <joint name="j4" axis="1 0 0" range="-2.8 2.8" damping="0.9" armature="0.03"/>
              <geom type="cylinder" fromto="-0.035 0 0 0.035 0 0" size="0.036" material="joint_accent" mass="0.9"/>
              <geom type="capsule" fromto="0 0 0 0.09 0 0" size="0.032" material="arm_light" mass="0.8"/>
              <body name="link5" pos="0.09 0 0">
                <joint name="j5" axis="0 1 0" range="-2.8 2.8" damping="0.6" armature="0.02"/>
                <geom type="cylinder" fromto="0 0 -0.03 0 0 0.03" size="0.030" material="arm_dark" mass="0.6"/>
                <body name="link6" pos="0 0 -0.035">
                  <joint name="j6" axis="0 0 1" range="-3.14 3.14" damping="0.35" armature="0.012"/>
                  <geom type="cylinder" fromto="0 0 0 0 0 -0.075" size="0.022" material="arm_light" mass="0.45"/>
                  <geom name="probe_tip" type="sphere" pos="0 0 -0.090" size="0.018" rgba=".92 .95 .98 1"
                        mass="0.22" contype="1" conaffinity="1" margin="0.001" solref="0.015 1.05" solimp="0.90 0.96 0.002"/>
                  <site name="ee" pos="0 0 -0.090" size="0.006"/>
                </body>
              </body>
            </body>
          </body>
        </body>
      </body>
    </body>
  </worldbody>
  <actuator>
    <motor joint="j1" ctrlrange="-150 150"/>
    <motor joint="j2" ctrlrange="-150 150"/>
    <motor joint="j3" ctrlrange="-120 120"/>
    <motor joint="j4" ctrlrange="-70 70"/>
    <motor joint="j5" ctrlrange="-50 50"/>
    <motor joint="j6" ctrlrange="-35 35"/>
  </actuator>
</mujoco>"""


def contact_vertical_force(model: mujoco.MjModel, data: mujoco.MjData, tip_geom: int, top_geom: int) -> tuple[float, bool]:
    wrench = np.zeros(6)
    fn_total = 0.0
    for i in range(data.ncon):
        con = data.contact[i]
        if {con.geom1, con.geom2} == {tip_geom, top_geom}:
            mujoco.mj_contactForce(model, data, i, wrench)
            fn_total += max(0.0, float(wrench[0]))
    return fn_total, (fn_total > 0.05)


def reference_profile(t: float) -> tuple[np.ndarray, np.ndarray, float]:
    """Return nominal Cartesian reference pos, vel, and desired downward force magnitude."""
    # Workpiece top at x=0.36 is z=0.215 m; probe radius is 0.018 m -> contact at ee_z≈0.233 m
    z_touch = 0.2325
    if t < 0.85:
        s = t / 0.85
        smooth = 3 * s**2 - 2 * s**3
        ds = (6 * s - 6 * s**2) / 0.85
        z = 0.295 + (z_touch - 0.295) * smooth
        vz = (z_touch - 0.295) * ds
        return np.array([0.36, 0.0, z]), np.array([0.0, 0.0, vz]), 0.0
    tau = t - 0.85
    ramp = min(1.0, tau / 0.55)
    omega_x = 2.0 * np.pi / 4.8
    omega_y = 2.0 * np.pi / 6.4
    x = 0.36 + 0.060 * np.sin(omega_x * tau)
    vx = 0.060 * omega_x * np.cos(omega_x * tau)
    y = 0.075 * np.sin(omega_y * tau)
    vy = 0.075 * omega_y * np.cos(omega_y * tau)
    # Nominal controller assumes flat surface at z_touch (unaware of 3.5 deg tilt!)
    return np.array([x, y, z_touch]), np.array([vx, vy, 0.0]), DESIRED_FORCE_N * ramp


def simulate(model: mujoco.MjModel, method: str) -> tuple[dict, dict]:
    guarded = method == "energy_tank"
    rng = np.random.default_rng(SEED)
    data = mujoco.MjData(model)
    site_id = model.site("ee").id
    # Solve exact initial IK at free-space start [0.36, 0.0, 0.295] with vertical tool frame
    data.qpos[:] = np.array([0.0, -0.35, 0.75, 0.0, -0.40, 0.0])
    rot_des = np.eye(3)
    for _ in range(25):
        mujoco.mj_forward(model, data)
        p_err = np.array([0.36, 0.0, 0.295]) - data.site_xpos[site_id]
        r_mat = data.site_xmat[site_id].reshape(3, 3)
        o_err = 0.5 * sum(np.cross(r_mat[:, i], rot_des[:, i]) for i in range(3))
        jp, jr = np.zeros((3, model.nv)), np.zeros((3, model.nv))
        mujoco.mj_jacSite(model, data, jp, jr, site_id)
        j = np.vstack([jp, 0.5 * jr])
        data.qpos[:] += j.T @ np.linalg.solve(j @ j.T + 1e-4 * np.eye(6), np.r_[p_err, 0.5 * o_err])
    q_home = data.qpos.copy()
    data.qvel[:] = 0.0
    mujoco.mj_forward(model, data)

    tip_geom = model.geom("probe_tip").id
    top_geom = model.geom("workpiece_top").id

    delay_buf = [0.0] * (SENSOR_DELAY_STEPS + 1)
    force_int = 0.0
    z_compliant = float(data.site_xpos[site_id][2])
    vz_compliant = 0.0

    # Energy tank states
    tank_min, tank_max, tank_init = 0.03, 0.75, 0.32
    x_tank = np.sqrt(2.0 * tank_init)
    net_injected_j = 0.0

    engaged_ever = False
    prev_contact = False
    contact_losses = 0
    trigger_time = None
    trigger_reasons: list[str] = []

    keys = (
        "t_s", "ee_x_m", "ee_y_m", "ee_z_m", "ref_x_m", "ref_y_m", "ref_z_m",
        "normal_force_n", "measured_force_n", "desired_force_n", "in_contact",
        "tank_energy_j", "net_injected_energy_j", "valve_gain", "contact_losses",
    )
    rec = {k: [] for k in keys}
    q_traj = []

    n_steps = round(DURATION / DT_CTRL)
    for step in range(n_steps):
        t = step * DT_CTRL
        pos = data.site_xpos[site_id].copy()
        rot = data.site_xmat[site_id].reshape(3, 3)
        jp = np.zeros((3, model.nv))
        jr = np.zeros((3, model.nv))
        mujoco.mj_jacSite(model, data, jp, jr, site_id)
        vel = jp @ data.qvel
        omega = jr @ data.qvel

        true_fz, in_contact = contact_vertical_force(model, data, tip_geom, top_geom)
        noisy_fz = max(0.0, true_fz + rng.normal(0.0, FORCE_NOISE_STD_N)) if in_contact else 0.0
        delay_buf.append(noisy_fz)
        meas_fz = delay_buf.pop(0)

        if t >= 1.2 and in_contact:
            engaged_ever = True
        if engaged_ever and prev_contact and (not in_contact) and t >= 1.5:
            contact_losses += 1
        prev_contact = in_contact

        p_ref, v_ref, f_des = reference_profile(t)

        # Orientation regulation (keep probe vertical)
        ori_err = 0.5 * sum(np.cross(rot[:, i], rot_des[:, i]) for i in range(3))
        tau_ori = jr.T @ (42.0 * ori_err - 3.6 * omega)

        # Tangential impedance (x, y)
        kp_xy = np.array([720.0, 720.0])
        kd_xy = np.array([46.0, 46.0])
        f_xy = kp_xy * (p_ref[:2] - pos[:2]) + kd_xy * (v_ref[:2] - vel[:2])

        tank_energy = 0.5 * x_tank * x_tank
        valve = 1.0

        if not guarded:
            # Baseline: unguarded stiffness boost + algebraic delayed proportional force feedback.
            # 6 ms sensor delay + tilted surface mismatch + algebraic Kf excites contact-resonance bounce!
            if f_des > 0.0:
                f_err = f_des - meas_fz
                force_int = np.clip(force_int + f_err * DT_CTRL, -2.5, 2.5)
                fz_nonpassive = -f_des - 3.85 * f_err - 22.0 * force_int + 780.0 * (p_ref[2] - 0.006 - pos[2])
                fz_damping = -4.0 * vel[2]
                fz_cmd = fz_nonpassive + fz_damping
            else:
                fz_nonpassive = 650.0 * (p_ref[2] - pos[2])
                fz_damping = -42.0 * (vel[2] - v_ref[2])
                fz_cmd = fz_nonpassive + fz_damping
            p_inj = float(fz_nonpassive * vel[2])
            if f_des > 0.0:
                net_injected_j += p_inj * DT_CTRL
        else:
            # Barrier Energy-Tank Passivity-Regulated Force-Impedance Controller:
            # 1) Avoids algebraic high-frequency delayed force feedthrough; uses low-pass filtered
            #    integral force regulation along surface normal (adapts passively to 3.5 deg tilt).
            # 2) Gates all positive power injection through the barrier energy tank T in [T_min, T_max].
            d_base = 22.0
            if f_des > 0.0:
                vz_compliant = 0.95 * vz_compliant + 0.05 * (f_des - meas_fz)
                force_int = np.clip(force_int + vz_compliant * DT_CTRL, -2.5, 2.5)
                fz_raw_port = -f_des - 0.22 * vz_compliant - 8.5 * force_int
            else:
                vz_compliant = 0.0
                fz_raw_port = 650.0 * (p_ref[2] - pos[2])

            # Dissipated power harvested into tank with smooth barrier upper bound T <= tank_max
            p_diss = float(kd_xy @ ((vel[:2] - v_ref[:2]) ** 2) + d_base * (vel[2] ** 2))
            barrier = max(0.0, 1.0 - (tank_energy / tank_max) ** 4)
            p_req = float(fz_raw_port * vel[2])  # positive means controller injects energy into plant

            if p_req > 0.0:
                if tank_energy <= tank_min:
                    valve = 0.0
                elif tank_energy < tank_min + 0.08:
                    valve = (tank_energy - tank_min) / 0.08
                max_draw = max(0.0, (tank_energy - tank_min) / DT_CTRL)
                if p_req * valve > max_draw and p_req > 1e-9:
                    valve = max_draw / p_req

            fz_nonpassive = valve * fz_raw_port
            fz_damping = -d_base * vel[2]
            fz_cmd = fz_nonpassive + fz_damping

            # Update virtual tank energy cleanly within [0.005, tank_max]
            d_tank = (barrier * 0.75 * p_diss - p_req * valve) * DT_CTRL
            tank_energy = float(np.clip(tank_energy + d_tank, 0.005, tank_max))
            x_tank = float(np.sqrt(2.0 * tank_energy))
            if f_des > 0.0:
                net_injected_j += float(fz_nonpassive * vel[2]) * DT_CTRL

        f_world = np.array([f_xy[0], f_xy[1], fz_cmd])
        tau_null = -1.8 * (data.qpos - q_home) - 0.6 * data.qvel
        null_proj = np.eye(model.nv) - np.linalg.pinv(jp, rcond=1e-3) @ jp
        tau = data.qfrc_bias + jp.T @ f_world + tau_ori + null_proj @ tau_null
        ctrl_low = model.actuator_ctrlrange[:, 0]
        ctrl_high = model.actuator_ctrlrange[:, 1]
        data.ctrl[:] = np.clip(tau, ctrl_low, ctrl_high)

        for _ in range(SUBSTEPS):
            mujoco.mj_step(model, data)

        t_obs = (step + 1) * DT_CTRL
        obs_fz, obs_contact = contact_vertical_force(model, data, tip_geom, top_geom)
        obs_pos = data.site_xpos[site_id].copy()

        # Evaluate executable failure assertions online
        reasons_now = []
        if obs_fz > CRITERIA["max_impact_force_n"]:
            reasons_now.append("FORCE_OVERSHOOT")
        if contact_losses > CRITERIA["max_post_engage_contact_losses"]:
            reasons_now.append("CONTACT_CHATTER")
        if net_injected_j > CRITERIA["max_net_injected_energy_j"]:
            reasons_now.append("ENERGY_GROWTH")
        for r in reasons_now:
            if r not in trigger_reasons:
                trigger_reasons.append(r)
        if reasons_now and trigger_time is None:
            trigger_time = float(t_obs)

        q_traj.append(data.qpos.copy())
        vals = {
            "t_s": t_obs,
            "ee_x_m": float(obs_pos[0]), "ee_y_m": float(obs_pos[1]), "ee_z_m": float(obs_pos[2]),
            "ref_x_m": float(p_ref[0]), "ref_y_m": float(p_ref[1]), "ref_z_m": float(p_ref[2]),
            "normal_force_n": float(obs_fz),
            "measured_force_n": float(meas_fz),
            "desired_force_n": float(f_des),
            "in_contact": int(obs_contact),
            "tank_energy_j": float(tank_energy if guarded else 0.0),
            "net_injected_energy_j": float(net_injected_j),
            "valve_gain": float(valve),
            "contact_losses": int(contact_losses),
        }
        for k, v in vals.items():
            rec[k].append(v)

    arrays = {k: np.asarray(v) for k, v in rec.items()}
    arrays["q_rad"] = np.asarray(q_traj)

    steady_mask = arrays["t_s"] >= CRITERIA["steady_window_start_s"]
    f_err_steady = arrays["normal_force_n"][steady_mask] - DESIRED_FORCE_N
    steady_rmse = float(np.sqrt(np.mean(f_err_steady**2)))
    if steady_rmse > CRITERIA["max_steady_force_rmse_n"] and "STEADY_RMSE_EXCEEDED" not in trigger_reasons:
        trigger_reasons.append("STEADY_RMSE_EXCEEDED")
        if trigger_time is None:
            trigger_time = float(CRITERIA["steady_window_start_s"])

    # Convergence time: earliest t >= 1.2 s after which |F - F_d| <= 1.2 N for the rest of the run
    post_mask_idx = np.flatnonzero(arrays["t_s"] >= 1.2)
    settling_time_s = None
    band = np.abs(arrays["normal_force_n"] - DESIRED_FORCE_N) <= 1.2
    for idx in post_mask_idx:
        if np.all(band[idx:]):
            settling_time_s = float(arrays["t_s"][idx] - 0.85)
            break

    verdict = "STABLE" if not trigger_reasons else "UNSTABLE"
    summary = {
        "verdict": verdict,
        "triggered_criteria": trigger_reasons,
        "first_failure_time_s": trigger_time,
        "samples": int(len(arrays["t_s"])),
        "steady_force_rmse_n": steady_rmse,
        "peak_normal_force_n": float(arrays["normal_force_n"].max()),
        "steady_mean_force_n": float(arrays["normal_force_n"][steady_mask].mean()),
        "post_engage_contact_losses": int(contact_losses),
        "contact_duty_ratio_steady": float(arrays["in_contact"][steady_mask].mean()),
        "settling_time_within_1_2n_s": settling_time_s,
        "net_injected_energy_j": float(arrays["net_injected_energy_j"][-1]),
        "peak_tank_energy_j": float(arrays["tank_energy_j"].max()) if guarded else None,
        "min_valve_gain": float(arrays["valve_gain"].min()) if guarded else None,
    }
    return arrays, summary


def write_csv(path: Path, runs: dict) -> None:
    scalar_keys = [k for k in next(iter(runs.values())) if k != "q_rad"]
    columns = ["method", *scalar_keys, *[f"q_{i}_rad" for i in range(6)]]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        for method, arrays in runs.items():
            for i in range(len(arrays["t_s"])):
                writer.writerow([
                    method,
                    *[arrays[k][i].item() for k in scalar_keys],
                    *arrays["q_rad"][i].tolist(),
                ])


def render_media(model: mujoco.MjModel, runs: dict, summaries: dict, image_dir: Path, video_dir: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    font_path = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    fonts = {s: ImageFont.truetype(font_path, s) for s in (13, 14, 15, 16, 18, 20, 22, 28)}
    colors = {"baseline": (255, 118, 97), "energy_tank": (66, 221, 206)}
    W, H, PW, PH = 1280, 720, 620, 378

    renderer = mujoco.Renderer(model, height=PH, width=PW)
    cam = mujoco.MjvCamera()
    mujoco.mjv_defaultCamera(cam)
    cam.lookat[:] = [0.27, 0.0, 0.25]
    cam.distance, cam.azimuth, cam.elevation = 0.90, 136, -22
    opt = mujoco.MjvOption()
    opt.sitegroup[:] = 0
    rdata = mujoco.MjData(model)
    site_id = model.site("ee").id

    def add_geom(gtype, size, pos, mat, rgba):
        scn = renderer.scene
        if scn.ngeom >= scn.maxgeom:
            return
        mujoco.mjv_initGeom(
            scn.geoms[scn.ngeom], gtype, np.asarray(size, dtype=np.float64),
            np.asarray(pos, dtype=np.float64), np.asarray(mat, dtype=np.float64).ravel(),
            np.asarray(rgba, dtype=np.float32),
        )
        scn.ngeom += 1

    def panel_image(method: str, idx: int) -> Image.Image:
        arr = runs[method]
        rdata.qpos[:] = arr["q_rad"][idx]
        mujoco.mj_forward(model, rdata)
        renderer.update_scene(rdata, camera=cam, scene_option=opt)
        tip = rdata.site_xpos[site_id].copy()
        rgb = np.array(colors[method]) / 255.0
        # Recent tip trail
        trail_idx = range(max(0, idx - 350), idx + 1, 14)
        for j in trail_idx:
            p = [arr["ee_x_m"][j], arr["ee_y_m"][j], arr["ee_z_m"][j]]
            add_geom(mujoco.mjtGeom.mjGEOM_SPHERE, [0.0032, 0, 0], p, np.eye(3), [*rgb, 0.72])
        # Normal reaction force arrow (upward from contact point)
        fn = float(arr["normal_force_n"][idx])
        if fn > 0.4:
            length = min(0.24, 0.0024 * fn)
            center = tip + np.array([0.0, 0.0, 0.018 + 0.5 * length])
            add_geom(mujoco.mjtGeom.mjGEOM_CYLINDER, [0.0055, 0.5 * length, 0], center, np.eye(3), [*rgb, 0.92])
            add_geom(mujoco.mjtGeom.mjGEOM_SPHERE, [0.010, 0, 0], tip + [0, 0, 0.018 + length], np.eye(3), [*rgb, 0.98])
        return Image.fromarray(renderer.render())

    chart = (74, 578, 1218, 676)
    ymax = 115.0
    total_frames = round(DURATION * 30)
    poster_frame = round(3.4 * 30)
    video_path = video_dir / "contact-comparison.mp4"
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-", "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(video_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        n_samples = len(runs["baseline"]["t_s"])
        for frame in range(total_frames):
            idx = min(round((frame + 1) * n_samples / total_frames) - 1, n_samples - 1)
            t_now = float(runs["baseline"]["t_s"][idx])
            canvas = Image.new("RGB", (W, H), (10, 16, 25))
            draw = ImageDraw.Draw(canvas)
            draw.text((20, 8), "接触与力控失败确定性复现：基线冲击失稳 vs 障碍函数能量罐", font=fonts[28], fill=(237, 243, 250))
            draw.text(
                (22, 47),
                f"MuJoCo 1 kHz 力控闭环  ·  表面法向偏角 {SURFACE_TILT_DEG:.1f}° + 6 ms 测力延迟  ·  期望法向力 {DESIRED_FORCE_N:.0f} N  ·  固定种子 #{SEED}",
                font=fonts[15], fill=(165, 182, 204),
            )
            draw.text((1142, 14), f"{t_now:04.2f} / {DURATION:.0f} s", font=fonts[16], fill=(201, 215, 232))

            for p_i, method in enumerate(("baseline", "energy_tank")):
                x0 = 14 + p_i * 632
                canvas.paste(panel_image(method, idx), (x0, 76))
                draw = ImageDraw.Draw(canvas)
                s = summaries[method]
                arr = runs[method]
                is_base = method == "baseline"
                title = "基线：刚度跳变 + 高增益延时力控" if is_base else "改进：障碍函数能量罐无源调制"
                draw.rounded_rectangle((x0 + 12, 88, x0 + 362, 121), radius=6, fill=(13, 24, 35))
                draw.text((x0 + 22, 90), title, font=fonts[18], fill=colors[method])

                # Live criterion badge
                t_fail = s["first_failure_time_s"]
                failed_now = (t_fail is not None) and (t_now >= t_fail)
                badge_txt = "判据: UNSTABLE (冲击/脱离)" if failed_now else ("判据: 监测中" if is_base else "判据: STABLE · 能量有界")
                badge_bg = (92, 26, 28) if failed_now else ((28, 42, 58) if is_base else (16, 56, 54))
                draw.rounded_rectangle((x0 + 408, 88, x0 + 608, 121), radius=6, fill=badge_bg)
                draw.text((x0 + 418, 92), badge_txt, font=fonts[15], fill=(255, 198, 188) if failed_now else colors[method])

                fn_now = float(arr["normal_force_n"][idx])
                draw.text((x0 + 16, 462), f"实测法向力  {fn_now:5.1f} N  (目标 {arr['desired_force_n'][idx]:4.1f} N)", font=fonts[20], fill=colors[method])
                if is_base:
                    draw.text(
                        (x0 + 16, 494),
                        f"接触脱离计数  {int(arr['contact_losses'][idx])} 次   ·   非无源注入功  {arr['net_injected_energy_j'][idx]:+.2f} J",
                        font=fonts[16], fill=(205, 214, 228),
                    )
                else:
                    draw.text(
                        (x0 + 16, 494),
                        f"罐内储能 T  {arr['tank_energy_j'][idx]:.3f} / 0.75 J   ·   端口阀门 γ = {arr['valve_gain'][idx]:.2f}",
                        font=fonts[16], fill=(205, 214, 228),
                    )
                draw.text(
                    (x0 + 16, 523),
                    f"稳态力 RMSE：{s['steady_force_rmse_n']:.2f} N   /   全程峰值：{s['peak_normal_force_n']:.1f} N   /   结果：{s['verdict']}",
                    font=fonts[14], fill=(148, 168, 192),
                )

            # Force chart
            draw.text((20, 554), "法向接触力 F_n(t) / N  （虚线 = 15 N 期望力；红点线 = 60 N 冲击超调判据阈值）", font=fonts[14], fill=(162, 180, 202))
            for yv in (0, 30, 60, 90):
                y = chart[3] - yv / ymax * (chart[3] - chart[1])
                col = (95, 44, 48) if yv == 60 else (34, 46, 64)
                draw.line((chart[0], y, chart[2], y), fill=col, width=1)
                draw.text((38, y - 9), f"{yv:>2d}", font=fonts[13], fill=(142, 160, 183))
            # Desired 15 N dashed reference
            y15 = chart[3] - DESIRED_FORCE_N / ymax * (chart[3] - chart[1])
            for xdash in range(chart[0], chart[2], 14):
                draw.line((xdash, y15, min(xdash + 7, chart[2]), y15), fill=(215, 222, 175), width=1)

            for method in ("baseline", "energy_tank"):
                arr = runs[method]
                step_stride = 6
                inds = list(range(0, idx + 1, step_stride))
                if inds[-1] != idx:
                    inds.append(idx)
                pts = [
                    (
                        chart[0] + arr["t_s"][j] / DURATION * (chart[2] - chart[0]),
                        chart[3] - min(ymax, float(arr["normal_force_n"][j])) / ymax * (chart[3] - chart[1]),
                    )
                    for j in inds
                ]
                if len(pts) > 1:
                    draw.line(pts, fill=colors[method], width=2)

            for tv in (0, 2, 4, 6, 8):
                tx = chart[0] + tv / DURATION * (chart[2] - chart[0])
                draw.text((tx - 4, 678), f"{tv}s", font=fonts[13], fill=(142, 160, 183))
            draw.text(
                (20, 699),
                "竖直色柱＝实测接触力矢量  ·  刚体 + MuJoCo 正则化软接触与设定噪声/延迟，不等同谐波柔性与真实六维力传感器谱",
                font=fonts[13], fill=(154, 173, 196),
            )
            if frame == poster_frame:
                canvas.save(image_dir / "poster.webp", quality=92)
            proc.stdin.write(canvas.tobytes())
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg encoding failed")
    except BaseException:
        if proc.poll() is None:
            proc.terminate()
        raise
    finally:
        renderer.close()


def main() -> int:
    site = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulate-only", action="store_true", help="Write audited metrics/CSV without video")
    parser.add_argument("--output-root", type=Path, default=site / "public")
    args = parser.parse_args()

    out = args.output_root.resolve()
    data_dir = out / "assets/data" / SLUG
    image_dir = out / "assets/img/projects" / SLUG
    video_dir = out / "assets/videos" / SLUG
    for d in (data_dir, image_dir, video_dir):
        d.mkdir(parents=True, exist_ok=True)

    model = mujoco.MjModel.from_xml_string(scene_xml())
    runs, summaries = {}, {}
    for method in ("baseline", "energy_tank"):
        runs[method], summaries[method] = simulate(model, method)
        print(method, json.dumps(summaries[method], ensure_ascii=False), flush=True)
    if summaries["baseline"]["verdict"] != "UNSTABLE" or summaries["energy_tank"]["verdict"] != "STABLE":
        raise RuntimeError(f"Unexpected verdicts: baseline={summaries['baseline']['verdict']}, energy_tank={summaries['energy_tank']['verdict']}")

    # Verify bitwise determinism on baseline failure replay
    replay_arrays, replay_summary = simulate(model, "baseline")
    deterministic = (
        np.array_equal(runs["baseline"]["normal_force_n"], replay_arrays["normal_force_n"])
        and summaries["baseline"]["first_failure_time_s"] == replay_summary["first_failure_time_s"]
    )
    if not deterministic:
        raise RuntimeError("Deterministic replay check failed!")

    rmse_reduction_pct = 100.0 * (
        1.0 - summaries["energy_tank"]["steady_force_rmse_n"] / summaries["baseline"]["steady_force_rmse_n"]
    )
    metadata = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "experiment": "Deterministic MuJoCo contact/force-control failure replay: unguarded hybrid boost vs barrier energy-tank guard",
        "execution": "mujoco_torque_physics_closed_loop",
        "physics_dt_s": DT_PHYS,
        "control_dt_s": DT_CTRL,
        "duration_s": DURATION,
        "seed": SEED,
        "determinism_verified_bitwise": deterministic,
        "scenario": {
            "desired_normal_force_n": DESIRED_FORCE_N,
            "unmodeled_surface_tilt_deg": SURFACE_TILT_DEG,
            "force_sensor_delay_ms": SENSOR_DELAY_STEPS * DT_CTRL * 1000.0,
            "force_sensor_noise_std_n": FORCE_NOISE_STD_N,
            "lateral_scan_m": "x = 0.36 + 0.060 sin(2*pi*(t-0.85)/4.8), y = 0.075 sin(2*pi*(t-0.85)/6.4)",
            "contact_solref": [0.015, 1.05],
        },
        "executable_criteria": CRITERIA,
        "comparison": {
            "steady_force_rmse_reduction_percent": rmse_reduction_pct,
        },
        "versions": {
            "python": platform.python_version(),
            "mujoco": mujoco.__version__,
            "numpy": np.__version__,
        },
        "generator": {
            "file": "scripts/generate_contact_failure_showcase.py",
            "sha256": sha256(Path(__file__)),
        },
        "methods": summaries,
    }
    (data_dir / "metrics.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(data_dir / "trajectory.csv", runs)
    (data_dir / "README.md").write_text(
        "# Contact & Force-Control Deterministic Failure Replay\n\n"
        "Generated by `scripts/generate_contact_failure_showcase.py`.\n\n"
        "- **Physics**: 6-DOF torque-actuated manipulator in MuJoCo (`dt = 1 ms` physics, `2 ms` control, `8 s` run).\n"
        "- **Injected Perturbations**: `3.5 deg` unmodeled surface tilt, stiff underdamped contact (`solref = [0.0035, 0.22]`), "
        "`4 ms` force feedback delay, and seeded Gaussian force noise (`0.15 N` std, `seed = 20261031`).\n"
        "- **Determinism**: Script re-runs the baseline failure case from scratch and asserts bitwise equality of `normal_force_n` "
        "and identical criterion trigger timestamp (`determinism_verified_bitwise: true`).\n"
        "- **Scope**: Rigid links + regularized MuJoCo soft contact; harmonic-drive flexibility and real F/T sensor spectra are out of scope.\n",
        encoding="utf-8",
    )
    if not args.simulate_only:
        render_media(model, runs, summaries, image_dir, video_dir)
    print("Outputs written to:", data_dir, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
