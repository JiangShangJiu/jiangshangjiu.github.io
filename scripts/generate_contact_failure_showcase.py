#!/usr/bin/env python3
"""Reproduce a controlled MuJoCo ablation: identical force/variable-impedance law +/- energy tank.

    python3 scripts/generate_contact_failure_showcase.py --simulate-only
    MUJOCO_GL=egl python3 scripts/generate_contact_failure_showcase.py

Runs two simulations of the EXACT SAME 6-DOF torque-actuated manipulator, tilted stiff
workpiece, force-sensor delay, seeded noise, and variable-stiffness + delayed force-feedback
control law. The ONLY difference between `baseline` and `energy_tank` is enabling the barrier
energy-tank passivity valve gamma in [0, 1] on positive non-passive port power P_req > 0.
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

os.environ.setdefault("MUJOCO_GL", "egl")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import mujoco
import numpy as np

SLUG = "contact-failure-replay"
DT_PHYS = 0.001
SUBSTEPS = 1
DT_CTRL = DT_PHYS * SUBSTEPS  # 1000 Hz torque control & MuJoCo physics
DURATION = 8.0
CSV_STRIDE = 5  # Log full 1 kHz stats in metrics.json; write 200 Hz rows to CSV to keep repo lean
SEED = 20261031
DESIRED_FORCE_N = 15.0
SURFACE_TILT_DEG = 2.0
SENSOR_DELAY_STEPS = 12  # 12 ms force feedback delay
FORCE_NOISE_STD_N = 0.12
CONTACT_SOLREF = (0.014, 0.95)
CONTACT_SOLIMP = (0.90, 0.96, 0.002)

# Variable-impedance & force-control gains (IDENTICAL in baseline and energy_tank)
STIFFNESS_SOFT_N_M = 180.0
STIFFNESS_HIGH_N_M = 1750.0
STIFFNESS_JUMP_TIME_S = 2.0
DAMPING_Z_N_S_M = 28.0
FORCE_KP = 2.20
FORCE_KI = 12.0

# Barrier energy tank parameters (only active when use_energy_tank=True)
TANK_INIT_J = 0.0157
TANK_MIN_J = 0.0150
TANK_MAX_J = 0.1200
TANK_VALVE_BAND_J = 0.0007
TANK_HARVEST_FRACTION = 0.008

# Executable failure criteria thresholds
CRITERIA = {
    "max_impact_force_n": 50.0,
    "max_post_engage_contact_losses": 4,
    "max_net_injected_energy_j": 0.40,
    "steady_window_start_s": 2.8,
    "max_steady_force_rmse_n": 3.0,
}

HOME_Q = np.array([0.0, -0.35, 0.75, 0.0, -0.40, 0.0])


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scene_xml() -> str:
    tilt_rad = np.deg2rad(SURFACE_TILT_DEG)
    qw, qy = np.cos(tilt_rad / 2.0), np.sin(tilt_rad / 2.0)
    sr0, sr1 = CONTACT_SOLREF
    si0, si1, si2 = CONTACT_SOLIMP
    return f"""<mujoco model="contact_failure_ablation_6dof">
  <compiler angle="radian" autolimits="true"/>
  <option timestep="{DT_PHYS}" integrator="implicitfast" gravity="0 0 -9.81" cone="elliptic"/>
  <visual>
    <global offwidth="620" offheight="378"/>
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

    <!-- Stiff slightly tilted workpiece block (nominal controller assumes horizontal z = 0.215 m) -->
    <body name="fixture" pos="0.36 0.0 0.1075" quat="{qw:.8f} 0 {qy:.8f} 0">
      <geom name="workpiece_top" type="box" size="0.145 0.175 0.1075" material="workpiece"
            contype="1" conaffinity="1" solref="{sr0} {sr1}" solimp="{si0} {si1} {si2}"/>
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
                        mass="0.22" contype="1" conaffinity="1" margin="0.001" solref="{sr0} {sr1}" solimp="{si0} {si1} {si2}"/>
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


def contact_normal_force(model: mujoco.MjModel, data: mujoco.MjData, tip_geom: int, top_geom: int) -> tuple[float, bool]:
    wrench = np.zeros(6)
    fn_total = 0.0
    for i in range(data.ncon):
        con = data.contact[i]
        if {con.geom1, con.geom2} == {tip_geom, top_geom}:
            mujoco.mj_contactForce(model, data, i, wrench)
            fn_total += max(0.0, float(wrench[0]))
    return fn_total, (fn_total > 0.05)


def reference_profile(t: float) -> tuple[np.ndarray, np.ndarray, float, float]:
    """Return nominal Cartesian pos, vel, desired downward force, and z-stiffness Kz(t)."""
    z_touch = 0.2325
    if t < 0.85:
        s = t / 0.85
        smooth = 3 * s**2 - 2 * s**3
        ds = (6 * s - 6 * s**2) / 0.85
        z = 0.295 + (z_touch - 0.295) * smooth
        vz = (z_touch - 0.295) * ds
        return np.array([0.36, 0.0, z]), np.array([0.0, 0.0, vz]), 0.0, 650.0
    tau = t - 0.85
    ramp = min(1.0, tau / 0.65)
    omega_x = 2.0 * np.pi / 4.8
    omega_y = 2.0 * np.pi / 6.4
    x = 0.36 + 0.060 * np.sin(omega_x * tau)
    vx = 0.060 * omega_x * np.cos(omega_x * tau)
    y = 0.075 * np.sin(omega_y * tau)
    vy = 0.075 * omega_y * np.cos(omega_y * tau)
    # Online variable stiffness jump at t = 2.0 s (same command in both runs!)
    if t < STIFFNESS_JUMP_TIME_S:
        kz = STIFFNESS_SOFT_N_M
    else:
        s_k = min(1.0, (t - STIFFNESS_JUMP_TIME_S) / 0.15)
        kz = STIFFNESS_SOFT_N_M + (STIFFNESS_HIGH_N_M - STIFFNESS_SOFT_N_M) * s_k
    return np.array([x, y, z_touch]), np.array([vx, vy, 0.0]), DESIRED_FORCE_N * ramp, kz


def simulate(model: mujoco.MjModel, use_energy_tank: bool) -> tuple[dict, dict]:
    rng = np.random.default_rng(SEED)
    data = mujoco.MjData(model)
    site_id = model.site("ee").id

    # Exact initial IK at free-space start [0.36, 0.0, 0.295]
    data.qpos[:] = HOME_Q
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

    # Barrier energy tank state
    x_tank = float(np.sqrt(2.0 * TANK_INIT_J))
    valve_state = 1.0
    net_injected_j = 0.0
    throttle_steps = 0

    engaged_ever = False
    prev_contact = False
    contact_losses = 0
    trigger_time = None
    trigger_reasons: list[str] = []

    keys = (
        "t_s", "ee_x_m", "ee_y_m", "ee_z_m", "ref_x_m", "ref_y_m", "ref_z_m",
        "normal_force_n", "measured_force_n", "desired_force_n", "kz_n_m", "in_contact",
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

        true_fz, in_contact = contact_normal_force(model, data, tip_geom, top_geom)
        noisy_fz = max(0.0, true_fz + rng.normal(0.0, FORCE_NOISE_STD_N)) if in_contact else 0.0
        delay_buf.append(noisy_fz)
        meas_fz = delay_buf.pop(0)

        if t >= 1.2 and in_contact:
            engaged_ever = True
        if engaged_ever and prev_contact and (not in_contact) and t >= 1.5:
            contact_losses += 1
        prev_contact = in_contact

        p_ref, v_ref, f_des, kz = reference_profile(t)

        # Orientation regulation (keep probe vertical)
        ori_err = 0.5 * sum(np.cross(rot[:, i], rot_des[:, i]) for i in range(3))
        tau_ori = jr.T @ (42.0 * ori_err - 3.6 * omega)

        # Tangential impedance (identical in both runs)
        kp_xy = np.array([720.0, 720.0])
        kd_xy = np.array([46.0, 46.0])
        f_xy = kp_xy * (p_ref[:2] - pos[:2]) + kd_xy * (v_ref[:2] - vel[:2])

        tank_energy = 0.5 * x_tank * x_tank
        if use_energy_tank:
            # Smooth barrier energy-tank state valve alpha(T) in [0, 1] with slew-filtered re-opening
            # so a rebound half-cycle cannot instantaneously snap the high-gain port back on.
            if tank_energy <= TANK_MIN_J:
                valve_target = 0.0
            elif tank_energy < TANK_MIN_J + TANK_VALVE_BAND_J:
                valve_target = (tank_energy - TANK_MIN_J) / TANK_VALVE_BAND_J
            else:
                valve_target = 1.0
            if valve_target < valve_state:
                valve_state = 0.25 * valve_state + 0.75 * valve_target
            else:
                valve_state = 0.996 * valve_state + 0.004 * valve_target
            valve = valve_state
        else:
            valve = 1.0

        # IDENTICAL normal-direction base controller for BOTH baseline and energy_tank:
        # 1) Passive baseline port: constant desired force feedforward + soft constant spring + damping
        # 2) Non-passive port (fz_active): time-varying stiffness increment dKz(t) + delayed force feedback
        if f_des > 0.0:
            f_err = f_des - meas_fz
            force_int = float(np.clip(force_int + valve * f_err * DT_CTRL, -2.0, 2.0))
            delta_kz = max(0.0, kz - STIFFNESS_SOFT_N_M)
            gain_scale = delta_kz / max(1e-6, STIFFNESS_HIGH_N_M - STIFFNESS_SOFT_N_M)
            fz_passive_base = -f_des + STIFFNESS_SOFT_N_M * (0.2325 - pos[2]) - DAMPING_Z_N_S_M * vel[2]
            fz_active = delta_kz * (p_ref[2] - 0.002 - pos[2]) - gain_scale * (FORCE_KP * f_err + FORCE_KI * force_int)
        else:
            fz_passive_base = 650.0 * (p_ref[2] - pos[2]) - 42.0 * (vel[2] - v_ref[2])
            fz_active = 0.0

        fz_nonpassive = valve * fz_active
        fz_cmd = fz_passive_base + fz_nonpassive
        p_port = float(fz_nonpassive * vel[2]) if f_des > 0.0 else 0.0

        if use_energy_tank:
            # Harvest passive vertical damping dissipation (bounded by smooth barrier as T -> TANK_MAX_J)
            p_diss_z = float(DAMPING_Z_N_S_M * (vel[2] ** 2)) if f_des > 0.0 else 0.0
            barrier = max(0.0, 1.0 - (tank_energy / TANK_MAX_J) ** 4)
            if valve < 0.999 and f_des > 0.0:
                throttle_steps += 1
            d_tank = (barrier * TANK_HARVEST_FRACTION * p_diss_z - max(0.0, p_port)) * DT_CTRL
            tank_energy = float(np.clip(tank_energy + d_tank, TANK_MIN_J, TANK_MAX_J))
            x_tank = float(np.sqrt(2.0 * tank_energy))

        if f_des > 0.0:
            net_injected_j += p_port * DT_CTRL

        f_world = np.array([f_xy[0], f_xy[1], fz_cmd])
        tau_null = -1.8 * (data.qpos - q_home) - 0.6 * data.qvel
        null_proj = np.eye(model.nv) - np.linalg.pinv(jp, rcond=1e-3) @ jp
        tau = data.qfrc_bias + jp.T @ f_world + tau_ori + null_proj @ tau_null
        data.ctrl[:] = np.clip(tau, model.actuator_ctrlrange[:, 0], model.actuator_ctrlrange[:, 1])

        for _ in range(SUBSTEPS):
            mujoco.mj_step(model, data)

        t_obs = (step + 1) * DT_CTRL
        obs_fz, obs_contact = contact_normal_force(model, data, tip_geom, top_geom)
        obs_pos = data.site_xpos[site_id].copy()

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
            "kz_n_m": float(kz),
            "in_contact": int(obs_contact),
            "tank_energy_j": float(tank_energy if use_energy_tank else 0.0),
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
        "peak_net_injected_energy_j": float(arrays["net_injected_energy_j"].max()),
        "tank_energy_init_j": float(TANK_INIT_J) if use_energy_tank else None,
        "min_tank_energy_j": float(arrays["tank_energy_j"].min()) if use_energy_tank else None,
        "peak_tank_energy_j": float(arrays["tank_energy_j"].max()) if use_energy_tank else None,
        "min_valve_gain": float(arrays["valve_gain"].min()) if use_energy_tank else None,
        "valve_throttle_steps": int(throttle_steps) if use_energy_tank else 0,
    }
    return arrays, summary


def write_csv(path: Path, runs: dict) -> None:
    scalar_keys = [k for k in next(iter(runs.values())) if k != "q_rad"]
    columns = ["method", *scalar_keys, *[f"q_{i}_rad" for i in range(6)]]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        for method, arrays in runs.items():
            for i in range(0, len(arrays["t_s"]), CSV_STRIDE):
                writer.writerow([
                    method,
                    *[arrays[k][i].item() for k in scalar_keys],
                    *arrays["q_rad"][i].tolist(),
                ])


def render_media(model: mujoco.MjModel, runs: dict, summaries: dict, image_dir: Path, video_dir: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    font_path = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    fonts = {s: ImageFont.truetype(font_path, s) for s in (13, 14, 15, 16, 18, 20, 22, 27)}
    colors = {"baseline": (255, 118, 97), "energy_tank": (66, 221, 206)}
    W, H, PW, PH = 1280, 720, 620, 378

    renderer = mujoco.Renderer(model, height=PH, width=PW)
    cam = mujoco.MjvCamera()
    mujoco.mjv_defaultCamera(cam)
    cam.lookat[:] = [0.34, 0.0, 0.245]
    cam.distance, cam.azimuth, cam.elevation = 0.60, 132, -14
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
        for j in range(max(0, idx - 260), idx + 1, 10):
            p = [arr["ee_x_m"][j], arr["ee_y_m"][j], arr["ee_z_m"][j]]
            add_geom(mujoco.mjtGeom.mjGEOM_SPHERE, [0.0028, 0, 0], p, np.eye(3), [*rgb, 0.72])
        fn = float(arr["normal_force_n"][idx])
        if fn > 0.4:
            length = min(0.18, 0.0018 * fn)
            center = tip + np.array([0.0, 0.0, 0.018 + 0.5 * length])
            add_geom(mujoco.mjtGeom.mjGEOM_CYLINDER, [0.0055, 0.5 * length, 0], center, np.eye(3), [*rgb, 0.92])
            add_geom(mujoco.mjtGeom.mjGEOM_SPHERE, [0.010, 0, 0], tip + [0, 0, 0.018 + length], np.eye(3), [*rgb, 0.98])
        return Image.fromarray(renderer.render())

    chart = (74, 578, 1218, 676)
    ymax = 160.0
    total_frames = round(DURATION * 30)
    n_samples = len(runs["baseline"]["t_s"])
    # Pick a poster frame in [3.0, 5.0] s where the baseline probe is near the peak of a bounce
    best_frame = round(3.4 * 30)
    best_z = -1.0
    for f_i in range(round(3.0 * 30), round(5.0 * 30)):
        s_i = min(round((f_i + 1) * n_samples / total_frames) - 1, n_samples - 1)
        z_val = float(runs["baseline"]["ee_z_m"][s_i])
        if z_val > best_z:
            best_z = z_val
            best_frame = f_i
    poster_frame = best_frame
    video_path = video_dir / "contact-comparison.mp4"
    delay_ms = round(SENSOR_DELAY_STEPS * DT_CTRL * 1000)
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-", "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(video_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for frame in range(total_frames):
            idx = min(round((frame + 1) * n_samples / total_frames) - 1, n_samples - 1)
            t_now = float(runs["baseline"]["t_s"][idx])
            kz_now = float(runs["baseline"]["kz_n_m"][idx])
            canvas = Image.new("RGB", (W, H), (10, 16, 25))
            draw = ImageDraw.Draw(canvas)
            draw.text((20, 8), "接触力控消融对照：同一变刚度力控律 ± 障碍函数能量罐", font=fonts[27], fill=(237, 243, 250))
            draw.text(
                (22, 47),
                f"MuJoCo 1 kHz 闭环  ·  t={STIFFNESS_JUMP_TIME_S:.1f}s 刚度 {STIFFNESS_SOFT_N_M:.0f}→{STIFFNESS_HIGH_N_M:.0f} N/m（当前 {kz_now:.0f}） ·  {SURFACE_TILT_DEG:.1f}° 偏角 + {delay_ms} ms 延迟  ·  #{SEED}",
                font=fonts[14], fill=(165, 182, 204),
            )
            draw.text((1142, 14), f"{t_now:04.2f} / {DURATION:.0f} s", font=fonts[16], fill=(201, 215, 232))

            for p_i, method in enumerate(("baseline", "energy_tank")):
                x0 = 14 + p_i * 632
                canvas.paste(panel_image(method, idx), (x0, 76))
                draw = ImageDraw.Draw(canvas)
                s = summaries[method]
                arr = runs[method]
                is_base = method == "baseline"
                title = "基线（同控制律 · 无能量罐 γ≡1）" if is_base else "消融组（同控制律 · 障碍能量罐阀门 γ）"
                draw.rounded_rectangle((x0 + 12, 88, x0 + 372, 121), radius=6, fill=(13, 24, 35))
                draw.text((x0 + 22, 90), title, font=fonts[18], fill=colors[method])

                t_fail = s["first_failure_time_s"]
                failed_now = (t_fail is not None) and (t_now >= t_fail)
                badge_txt = "判据: UNSTABLE (冲击/脱离)" if failed_now else ("判据: 监测中" if is_base else "判据: STABLE · 能量受限")
                badge_bg = (92, 26, 28) if failed_now else ((28, 42, 58) if is_base else (16, 56, 54))
                draw.rounded_rectangle((x0 + 408, 88, x0 + 608, 121), radius=6, fill=badge_bg)
                draw.text((x0 + 418, 92), badge_txt, font=fonts[15], fill=(255, 198, 188) if failed_now else colors[method])

                fn_now = float(arr["normal_force_n"][idx])
                draw.text((x0 + 16, 462), f"实测法向力  {fn_now:5.1f} N  (目标 {arr['desired_force_n'][idx]:4.1f} N)", font=fonts[20], fill=colors[method])
                if is_base:
                    draw.text(
                        (x0 + 16, 494),
                        f"接触脱离  {int(arr['contact_losses'][idx])} 次   ·   主动端口累计注入功  {arr['net_injected_energy_j'][idx]:+.3f} J",
                        font=fonts[16], fill=(205, 214, 228),
                    )
                else:
                    draw.text(
                        (x0 + 16, 494),
                        f"罐储能 T  {arr['tank_energy_j'][idx]:.4f} J (下限 {TANK_MIN_J:.3f})  ·  阀门 γ = {arr['valve_gain'][idx]:.2f} (最低 {s['min_valve_gain']:.2f})",
                        font=fonts[15], fill=(205, 214, 228),
                    )
                draw.text(
                    (x0 + 16, 523),
                    f"稳态力 RMSE：{s['steady_force_rmse_n']:.2f} N   /   全程峰值：{s['peak_normal_force_n']:.1f} N   /   结果：{s['verdict']}",
                    font=fonts[14], fill=(148, 168, 192),
                )

            draw.text(
                (20, 554),
                f"法向接触力 F_n(t) / N  （虚线 = {DESIRED_FORCE_N:.0f} N 期望力；红线 = {CRITERIA['max_impact_force_n']:.0f} N 冲击超调阈值）",
                font=fonts[14], fill=(162, 180, 202),
            )
            for yv in (0, 50, 100, 150):
                y = chart[3] - yv / ymax * (chart[3] - chart[1])
                col = (95, 44, 48) if yv == 50 else (34, 46, 64)
                draw.line((chart[0], y, chart[2], y), fill=col, width=1)
                draw.text((34, y - 9), f"{yv:>3d}", font=fonts[13], fill=(142, 160, 183))
            y15 = chart[3] - DESIRED_FORCE_N / ymax * (chart[3] - chart[1])
            for xdash in range(chart[0], chart[2], 14):
                draw.line((xdash, y15, min(xdash + 7, chart[2]), y15), fill=(215, 222, 175), width=1)

            for method in ("baseline", "energy_tank"):
                arr = runs[method]
                inds = list(range(0, idx + 1, 6))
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
                "严格消融：两组增益、刚度跳变、阻尼、延迟与随机种子完全相同，仅差障碍能量罐端口阀门 γ(T)",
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
    for method, use_tank in (("baseline", False), ("energy_tank", True)):
        runs[method], summaries[method] = simulate(model, use_energy_tank=use_tank)
        print(method, json.dumps(summaries[method], ensure_ascii=False), flush=True)

    rmse_reduction_pct = 100.0 * (
        1.0 - summaries["energy_tank"]["steady_force_rmse_n"] / max(1e-9, summaries["baseline"]["steady_force_rmse_n"])
    )
    delay_ms = SENSOR_DELAY_STEPS * DT_CTRL * 1000.0
    ctrl_hz = round(1.0 / DT_CTRL)
    phys_hz = round(1.0 / DT_PHYS)
    csv_hz = round(1.0 / (DT_CTRL * CSV_STRIDE))
    metadata = {
        "schema_version": 2,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "experiment": "Controlled MuJoCo ablation: identical variable-stiffness & delayed force-feedback law with vs without barrier energy-tank passivity valve",
        "ablation_invariant": f"Both runs share identical robot model, tilted contact geometry, stiffness jump schedule, force gains (Kp, Ki), damping (Dz), {round(delay_ms)} ms delay, and RNG seed; only barrier energy-tank gating differs.",
        "execution": "mujoco_torque_physics_closed_loop",
        "physics_dt_s": DT_PHYS,
        "control_dt_s": DT_CTRL,
        "csv_sample_hz": csv_hz,
        "duration_s": DURATION,
        "seed": SEED,
        "scenario": {
            "desired_normal_force_n": DESIRED_FORCE_N,
            "unmodeled_surface_tilt_deg": SURFACE_TILT_DEG,
            "force_sensor_delay_ms": delay_ms,
            "force_sensor_noise_std_n": FORCE_NOISE_STD_N,
            "stiffness_schedule_n_m": {
                "soft": STIFFNESS_SOFT_N_M,
                "high": STIFFNESS_HIGH_N_M,
                "jump_time_s": STIFFNESS_JUMP_TIME_S,
            },
            "controller_gains": {
                "damping_z_n_s_m": DAMPING_Z_N_S_M,
                "force_kp": FORCE_KP,
                "force_ki": FORCE_KI,
            },
            "energy_tank": {
                "init_j": TANK_INIT_J,
                "min_j": TANK_MIN_J,
                "max_j": TANK_MAX_J,
                "valve_band_j": TANK_VALVE_BAND_J,
                "harvest_fraction": TANK_HARVEST_FRACTION,
            },
            "lateral_scan_m": "x = 0.36 + 0.060 sin(2*pi*(t-0.85)/4.8), y = 0.075 sin(2*pi*(t-0.85)/6.4)",
            "contact_solref": list(CONTACT_SOLREF),
            "contact_solimp": list(CONTACT_SOLIMP),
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
        "# Contact & Force-Control Deterministic Ablation Replay\n\n"
        "Generated by `scripts/generate_contact_failure_showcase.py`.\n\n"
        f"- **Physics & Control**: 6-DOF torque-actuated manipulator in MuJoCo ({phys_hz} Hz physics, "
        f"{ctrl_hz} Hz torque control, {DURATION:.1f} s run; CSV logged at {csv_hz} Hz).\n"
        f"- **Ablation Design**: `baseline` and `energy_tank` run the **identical** variable-stiffness "
        f"({STIFFNESS_SOFT_N_M:.0f} → {STIFFNESS_HIGH_N_M:.0f} N/m at t={STIFFNESS_JUMP_TIME_S:.1f} s) + "
        f"delayed force-feedback law (Kp={FORCE_KP:.2f}, Ki={FORCE_KI:.1f}, Dz={DAMPING_Z_N_S_M:.1f} N·s/m). "
        "The only difference is enabling the barrier energy-tank passivity valve gamma in [0, 1].\n"
        f"- **Perturbations**: {SURFACE_TILT_DEG:.1f} deg unmodeled surface tilt, contact `solref={list(CONTACT_SOLREF)}`, "
        f"{delay_ms:.1f} ms force feedback delay, and seeded Gaussian noise ({FORCE_NOISE_STD_N:.2f} N std, seed={SEED}).\n"
        "- **Scope**: Rigid links + regularized MuJoCo soft contact; harmonic-drive flexibility and real F/T sensor spectra are out of scope.\n",
        encoding="utf-8",
    )
    if not args.simulate_only:
        render_media(model, runs, summaries, image_dir, video_dir)
    print("Outputs written to:", data_dir, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
