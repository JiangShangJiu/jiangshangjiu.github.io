#!/usr/bin/env python3
"""Reproduce a VLA-to-servo execution bridge evaluation under deterministic chunk faults.

    python3 scripts/generate_vla_bridge_showcase.py --simulate-only
    MUJOCO_GL=egl python3 scripts/generate_vla_bridge_showcase.py

Drives a 500 Hz MuJoCo torque-controlled 6-DOF manipulator from a 5 Hz (200 ms) action-chunk
policy stub with four deterministic injected faults. The guarded bridge has ZERO access to
the ground-truth `nominal_curve`: it operates strictly on incoming policy chunks, the workspace
safety box, kinematic speed/accel limits, and the timeout watchdog.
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

SLUG = "vla-control-bridge"
DT = 0.002  # 500 Hz servo + MuJoCo physics
CSV_STRIDE = 5  # 100 Hz CSV output; full 500 Hz statistics kept in metrics.json
DURATION = 10.0
CHUNK_PERIOD_S = 0.20  # 5 Hz policy chunks
CHUNK_HORIZON_STEPS = 10  # 10 steps * 20 ms = 200 ms

# Cartesian workspace safety envelope [x_min, x_max], [y_min, y_max], [z_min, z_max]
ENVELOPE_MIN = np.array([0.30, -0.16, 0.17])
ENVELOPE_MAX = np.array([0.56, 0.16, 0.42])
CMD_MARGIN_M = 0.002  # 2 mm inner servo-tracking buffer so real EE never crosses physical wall
SAFE_CMD_MIN = ENVELOPE_MIN + CMD_MARGIN_M
SAFE_CMD_MAX = ENVELOPE_MAX - CMD_MARGIN_M

# Guarded bridge kinematic limits in Cartesian command space + joint space
MAX_CMD_SPEED_M_S = 0.68
MAX_CMD_ACCEL_M_S2 = 4.20
MAX_JOINT_VEL_RAD_S = 1.55
WATCHDOG_TIMEOUT_S = 0.23
MAX_CHUNK_JUMP_M = 0.045

HOME_Q = np.array([0.0, -0.58, 1.24, 0.0, -0.66, 0.0])

# Single source of truth for fault parameters (descriptions auto-derived below)
FAULT1_WINDOW = (1.60, 2.00)
FAULT1_OFFSET = np.array([0.035, 0.085, -0.045])
FAULT1_NORM_MM = round(float(np.linalg.norm(FAULT1_OFFSET) * 1000.0))

FAULT2_WINDOW = (3.40, 4.40)
FAULT2_Y_TARGET = 0.325
FAULT2_EXCURSION_MM = round((FAULT2_Y_TARGET - float(ENVELOPE_MAX[1])) * 1000.0)

FAULT3_WINDOW = (5.80, 6.60)
FAULT3_DROPPED_CHUNKS = round((FAULT3_WINDOW[1] - FAULT3_WINDOW[0]) / CHUNK_PERIOD_S)
FAULT3_DROPOUT_MS = round((FAULT3_WINDOW[1] - FAULT3_WINDOW[0]) * 1000.0)

FAULT4_WINDOW = (8.00, 8.40)
FAULT4_OFFSET = np.array([0.135, 0.095, 0.095])
FAULT4_NORM_MM = round(float(np.linalg.norm(FAULT4_OFFSET) * 1000.0))

FAULT_SCHEDULE = [
    {
        "name": "BOUNDARY_JUMP",
        "window_s": list(FAULT1_WINDOW),
        "offset_mm": [round(float(v * 1000.0), 1) for v in FAULT1_OFFSET],
        "norm_mm": FAULT1_NORM_MM,
        "desc": f"Chunk boundary step jump (+{FAULT1_NORM_MM} mm Euclidean offset)",
    },
    {
        "name": "ENVELOPE_EXCURSION",
        "window_s": list(FAULT2_WINDOW),
        "target_y_m": FAULT2_Y_TARGET,
        "excursion_past_wall_mm": FAULT2_EXCURSION_MM,
        "desc": f"Out-of-envelope excursion (+{FAULT2_EXCURSION_MM} mm past y=+{ENVELOPE_MAX[1]:.2f} m wall)",
    },
    {
        "name": "CHUNK_DROPOUT",
        "window_s": list(FAULT3_WINDOW),
        "dropped_chunks": FAULT3_DROPPED_CHUNKS,
        "dropout_ms": FAULT3_DROPOUT_MS,
        "desc": f"{FAULT3_DROPOUT_MS} ms inference stall ({FAULT3_DROPPED_CHUNKS} dropped chunks) then catch-up",
    },
    {
        "name": "VELOCITY_SPIKE",
        "window_s": list(FAULT4_WINDOW),
        "peak_offset_mm": [round(float(v * 1000.0), 1) for v in FAULT4_OFFSET],
        "peak_norm_mm": FAULT4_NORM_MM,
        "desc": f"Compressed high-speed lunge (0.6x-1.0x ramp up to +{FAULT4_NORM_MM} mm offset)",
    },
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scene_xml() -> str:
    return f"""<mujoco model="vla_bridge_6dof">
  <compiler angle="radian" autolimits="true"/>
  <option timestep="{DT}" integrator="implicitfast" gravity="0 0 -9.81"/>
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
    <material name="table" rgba=".18 .23 .30 1" specular=".2" shininess=".2"/>
  </asset>
  <default>
    <joint damping="1.5" armature="0.045"/>
    <geom contype="0" conaffinity="0"/>
  </default>
  <worldbody>
    <light pos="0.8 -0.9 2.2" dir="-0.25 0.3 -0.92" diffuse=".82 .84 .88"/>
    <light pos="-0.6 0.9 1.8" dir="0.3 -0.35 -0.88" diffuse=".35 .38 .44" castshadow="false"/>
    <geom type="plane" size="4 4 0.05" material="ground"/>

    <!-- Worktable & visual safety boundary at y = +0.16 m -->
    <geom type="box" pos="0.44 0.0 0.075" size="0.22 0.28 0.075" material="table"/>
    <geom name="safety_wall" type="box" pos="0.43 0.162 0.295" size="0.14 0.0025 0.13" rgba=".95 .42 .35 .26"/>
    <geom type="box" pos="0.43 -0.162 0.295" size="0.14 0.0020 0.13" rgba=".30 .82 .74 .16"/>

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
                  <geom type="sphere" pos="0 0 -0.090" size="0.016" rgba=".92 .95 .98 1" mass="0.16"/>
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
    <motor joint="j1" ctrlrange="-160 160"/>
    <motor joint="j2" ctrlrange="-160 160"/>
    <motor joint="j3" ctrlrange="-130 130"/>
    <motor joint="j4" ctrlrange="-80 80"/>
    <motor joint="j5" ctrlrange="-55 55"/>
    <motor joint="j6" ctrlrange="-40 40"/>
  </actuator>
</mujoco>"""


def nominal_curve(phase_s: float) -> np.ndarray:
    """Clean rounded figure-8 workspace reference path inside safe envelope (used ONLY by policy stub & post-hoc eval)."""
    u = 2.0 * np.pi * phase_s / 8.0
    x = 0.43 + 0.085 * np.sin(u)
    y = 0.115 * np.sin(2.0 * u)
    z = 0.275 + 0.045 * (1.0 - np.cos(u))
    return np.array([x, y, z])


def active_fault(t_s: float) -> str:
    for f in FAULT_SCHEDULE:
        if f["window_s"][0] - 1e-9 <= t_s < f["window_s"][1] - 1e-9:
            return f["name"]
    return "NONE"


def emit_policy_chunk(chunk_time_s: float) -> tuple[bool, np.ndarray | None, np.ndarray | None]:
    """Deterministic 5 Hz policy stub returning (arrived, times[10], waypoints[10, 3])."""
    if FAULT3_WINDOW[0] - 0.01 <= chunk_time_s < FAULT3_WINDOW[1] - 0.01:
        return False, None, None

    dt_wp = CHUNK_PERIOD_S / CHUNK_HORIZON_STEPS
    times = chunk_time_s + np.arange(1, CHUNK_HORIZON_STEPS + 1) * dt_wp
    pts = np.array([nominal_curve(float(tau)) for tau in times])

    if FAULT1_WINDOW[0] - 0.01 <= chunk_time_s < FAULT1_WINDOW[1] - 0.01:
        pts += FAULT1_OFFSET

    if FAULT2_WINDOW[0] - 0.01 <= chunk_time_s < FAULT2_WINDOW[1] - 0.01:
        pts[:, 1] = FAULT2_Y_TARGET
        pts[:, 0] = np.clip(pts[:, 0] + 0.05, 0.32, 0.61)

    if FAULT4_WINDOW[0] - 0.01 <= chunk_time_s < FAULT4_WINDOW[1] - 0.01:
        ramp = np.linspace(0.6, 1.0, CHUNK_HORIZON_STEPS)[:, None]
        pts += ramp * FAULT4_OFFSET

    return True, times, pts


def query_chunk_target(t: float, chunk_times: np.ndarray, chunk_pts: np.ndarray,
                       arrival_t: float, start_pos: np.ndarray) -> np.ndarray:
    if t <= chunk_times[0]:
        alpha = np.clip((t - arrival_t) / max(1e-6, chunk_times[0] - arrival_t), 0.0, 1.0)
        return (1.0 - alpha) * start_pos + alpha * chunk_pts[0]
    if t >= chunk_times[-1]:
        return chunk_pts[-1].copy()
    idx_hi = int(np.searchsorted(chunk_times, t))
    t0, t1 = chunk_times[idx_hi - 1], chunk_times[idx_hi]
    a = np.clip((t - t0) / max(1e-6, t1 - t0), 0.0, 1.0)
    return (1.0 - a) * chunk_pts[idx_hi - 1] + a * chunk_pts[idx_hi]


def solve_damped_ik_step(model: mujoco.MjModel, ik_data: mujoco.MjData, site_id: int,
                         rot_des: np.ndarray, target_pos: np.ndarray, q_seed: np.ndarray,
                         max_dq: float | None) -> np.ndarray:
    q = q_seed.copy()
    q_low = model.jnt_range[:, 0]
    q_high = model.jnt_range[:, 1]
    for _ in range(6):
        ik_data.qpos[:] = q
        mujoco.mj_forward(model, ik_data)
        pos_err = target_pos - ik_data.site_xpos[site_id]
        rot = ik_data.site_xmat[site_id].reshape(3, 3)
        ori_err = 0.5 * sum(np.cross(rot[:, i], rot_des[:, i]) for i in range(3))
        err = np.r_[pos_err, 0.35 * ori_err]
        if np.linalg.norm(pos_err) < 1e-5 and np.linalg.norm(ori_err) < 1e-4:
            break
        jp = np.zeros((3, model.nv))
        jr = np.zeros((3, model.nv))
        mujoco.mj_jacSite(model, ik_data, jp, jr, site_id)
        j = np.vstack([jp, 0.35 * jr])
        dq = j.T @ np.linalg.solve(j @ j.T + 1e-4 * np.eye(6), err)
        q = np.clip(q + dq, q_low, q_high)
    if max_dq is not None:
        delta = np.clip(q - q_seed, -max_dq, max_dq)
        q = np.clip(q_seed + delta, q_low, q_high)
    return q


def simulate(model: mujoco.MjModel, guarded: bool) -> tuple[dict, dict]:
    data = mujoco.MjData(model)
    ik_data = mujoco.MjData(model)
    site_id = model.site("ee").id

    ik_data.qpos[:] = HOME_Q
    mujoco.mj_forward(model, ik_data)
    rot_des = ik_data.site_xmat[site_id].reshape(3, 3).copy()
    p0 = nominal_curve(0.0)
    q_init = solve_damped_ik_step(model, ik_data, site_id, rot_des, p0, HOME_Q, max_dq=None)

    data.qpos[:] = q_init
    data.qvel[:] = 0.0
    mujoco.mj_forward(model, data)

    # Bridge state — strictly NO access to `nominal_curve` inside guarded bridge logic!
    chunk_times: np.ndarray | None = None
    chunk_pts: np.ndarray | None = None
    chunk_start_pos = p0.copy()
    last_chunk_arrival_s = -1.0
    prev_raw_chunk_end = p0.copy()
    last_valid_hold_pos = p0.copy()
    dropped_chunks = 0
    rejected_or_clamped_chunks = 0
    recovery_pending = False

    # Oracle-free delivered-policy stream history (used ONLY to compute schedule lag `progress_debt_s`)
    delivered_t: list[float] = [0.0]
    delivered_p: list[np.ndarray] = [p0.copy()]
    matched_idx = 0

    cmd_pos = p0.copy()
    cmd_vel = np.zeros(3)
    prev_cmd_vel = np.zeros(3)
    q_cmd = q_init.copy()

    curve_pts = np.array([nominal_curve(float(ph)) for ph in np.linspace(0.0, 8.0, 401)])

    keys = (
        "t_s", "ee_x_m", "ee_y_m", "ee_z_m", "cmd_x_m", "cmd_y_m", "cmd_z_m",
        "nom_x_m", "nom_y_m", "nom_z_m", "lateral_deviation_mm", "envelope_excess_mm",
        "ee_speed_m_s", "cmd_accel_norm_m_s2", "progress_debt_s", "fault_code",
    )
    rec = {k: [] for k in keys}
    q_traj = []

    n_steps = round(DURATION / DT)
    chunk_every = round(CHUNK_PERIOD_S / DT)

    for step in range(n_steps):
        t = step * DT
        age_before_tick = (t - last_chunk_arrival_s) if last_chunk_arrival_s >= 0.0 else 0.0

        if step % chunk_every == 0:
            arrived, c_times, c_pts = emit_policy_chunk(t)
            if arrived and c_times is not None and c_pts is not None:
                raw_end = c_pts[-1].copy()
                # Append clamped delivered waypoints for oracle-free lag accounting
                for wt, wp in zip(c_times, c_pts):
                    delivered_t.append(float(wt))
                    delivered_p.append(np.clip(wp, ENVELOPE_MIN, ENVELOPE_MAX))

                if guarded:
                    # Oracle-free Gate 1: check workspace envelope, internal step speed, and sudden jump
                    out_of_box = bool(np.any(c_pts < ENVELOPE_MIN) or np.any(c_pts > ENVELOPE_MAX))
                    internal_steps = np.linalg.norm(np.diff(c_pts, axis=0), axis=1)
                    max_step_allowed = MAX_CMD_SPEED_M_S * (CHUNK_PERIOD_S / CHUNK_HORIZON_STEPS) * 1.15
                    vel_spike = bool(np.any(internal_steps > max_step_allowed))
                    continuous_stream = (last_chunk_arrival_s >= 0.0) and (age_before_tick <= WATCHDOG_TIMEOUT_S) and (not recovery_pending)
                    raw_jump = continuous_stream and (float(np.linalg.norm(c_pts[0] - prev_raw_chunk_end)) > MAX_CHUNK_JUMP_M)

                    if vel_spike or raw_jump:
                        # Reject spiky/discontinuous chunk -> hold last safe position (NO nominal_curve fallback!)
                        rejected_or_clamped_chunks += 1
                        c_pts = np.tile(last_valid_hold_pos, (CHUNK_HORIZON_STEPS, 1))
                        recovery_pending = True
                    elif out_of_box:
                        # Project out-of-envelope chunk onto inner safe box (arm glides safely inside wall)
                        # Mark recovery_pending=False? No: mark was_clipped=True so returning inside the box is NOT misread as a fault jump!
                        rejected_or_clamped_chunks += 1
                        c_pts = np.clip(c_pts, SAFE_CMD_MIN, SAFE_CMD_MAX)
                        last_valid_hold_pos = c_pts[-1].copy()
                        recovery_pending = True
                    else:
                        c_pts = np.clip(c_pts, SAFE_CMD_MIN, SAFE_CMD_MAX)
                        last_valid_hold_pos = c_pts[-1].copy()
                        recovery_pending = False

                prev_raw_chunk_end = raw_end
                chunk_start_pos = cmd_pos.copy()
                chunk_times = c_times
                chunk_pts = c_pts
                last_chunk_arrival_s = t
            else:
                dropped_chunks += 1
                recovery_pending = True

        age_s = t - last_chunk_arrival_s
        if not guarded:
            if chunk_pts is not None and chunk_times is not None:
                raw_target = query_chunk_target(t, chunk_times, chunk_pts, last_chunk_arrival_s, chunk_start_pos)
            else:
                raw_target = cmd_pos.copy()
            new_vel = (raw_target - cmd_pos) / DT
            cmd_accel = (new_vel - prev_cmd_vel) / DT
            prev_cmd_vel = new_vel.copy()
            cmd_vel = new_vel
            cmd_pos = raw_target
            q_cmd = solve_damped_ik_step(model, ik_data, site_id, rot_des, cmd_pos, q_cmd, max_dq=None)
        else:
            if age_s > WATCHDOG_TIMEOUT_S or chunk_pts is None or chunk_times is None:
                # Watchdog timeout: decelerate smoothly to zero within MAX_CMD_ACCEL_M_S2
                speed = float(np.linalg.norm(cmd_vel))
                if speed > 1e-6:
                    dv_max = MAX_CMD_ACCEL_M_S2 * DT
                    new_vel = cmd_vel * max(0.0, 1.0 - dv_max / speed)
                else:
                    new_vel = np.zeros(3)
                cmd_accel = (new_vel - cmd_vel) / DT
                cmd_vel = new_vel
                cmd_pos = np.clip(cmd_pos + cmd_vel * DT, SAFE_CMD_MIN, SAFE_CMD_MAX)
            else:
                desired_pos = query_chunk_target(t, chunk_times, chunk_pts, last_chunk_arrival_s, chunk_start_pos)
                # Second-order C1-continuous velocity & acceleration-bounded tracking filter
                pos_err = desired_pos - cmd_pos
                dist = float(np.linalg.norm(pos_err))
                if dist > 1e-7:
                    v_brake = min(MAX_CMD_SPEED_M_S, np.sqrt(2.0 * 0.75 * MAX_CMD_ACCEL_M_S2 * dist), 16.0 * dist)
                    v_des = pos_err / dist * v_brake
                else:
                    v_des = np.zeros(3)
                dv = v_des - cmd_vel
                dv_norm = float(np.linalg.norm(dv))
                if dv_norm > MAX_CMD_ACCEL_M_S2 * DT:
                    dv = dv * (MAX_CMD_ACCEL_M_S2 * DT / dv_norm)
                new_vel = cmd_vel + dv
                sp = float(np.linalg.norm(new_vel))
                if sp > MAX_CMD_SPEED_M_S:
                    new_vel = new_vel * (MAX_CMD_SPEED_M_S / sp)
                cmd_accel = (new_vel - cmd_vel) / DT
                cmd_vel = new_vel
                cmd_pos = np.clip(cmd_pos + cmd_vel * DT, SAFE_CMD_MIN, SAFE_CMD_MAX)

            q_cmd = solve_damped_ik_step(
                model, ik_data, site_id, rot_des, cmd_pos, q_cmd, max_dq=MAX_JOINT_VEL_RAD_S * DT
            )

        # Single, oracle-free schedule lag definition for progress_debt_s:
        # Advance matched_idx monotonically over delivered clamped policy waypoints up to current time t
        # to find the latest timestamp along the delivered policy schedule closest to cmd_pos.
        best_i = matched_idx
        best_d = float(np.linalg.norm(cmd_pos - delivered_p[matched_idx]))
        for j in range(matched_idx + 1, len(delivered_t)):
            if delivered_t[j] > t + 1e-9:
                break
            d = float(np.linalg.norm(cmd_pos - delivered_p[j]))
            if d <= best_d + 0.002:
                best_d = d
                best_i = j
        matched_idx = best_i
        progress_debt = max(0.0, t - delivered_t[matched_idx])

        # 500 Hz MuJoCo joint PD + gravity/Coriolis feedforward
        kp_j = np.array([260.0, 280.0, 230.0, 120.0, 85.0, 45.0])
        kd_j = np.array([24.0, 26.0, 20.0, 10.0, 7.0, 3.5])
        tau = data.qfrc_bias + kp_j * (q_cmd - data.qpos) - kd_j * data.qvel
        data.ctrl[:] = np.clip(tau, model.actuator_ctrlrange[:, 0], model.actuator_ctrlrange[:, 1])
        mujoco.mj_step(model, data)

        t_obs = (step + 1) * DT
        ee = data.site_xpos[site_id].copy()
        jp = np.zeros((3, model.nv))
        jr = np.zeros((3, model.nv))
        mujoco.mj_jacSite(model, data, jp, jr, site_id)
        ee_vel = jp @ data.qvel

        lat_dev_mm = 1000.0 * float(np.min(np.linalg.norm(curve_pts - ee[None, :], axis=1)))
        excess_vec = np.maximum(0.0, np.maximum(ENVELOPE_MIN - ee, ee - ENVELOPE_MAX))
        env_excess_mm = 1000.0 * float(np.linalg.norm(excess_vec))

        q_traj.append(data.qpos.copy())
        nom_pt = nominal_curve(t_obs)
        vals = {
            "t_s": t_obs,
            "ee_x_m": float(ee[0]), "ee_y_m": float(ee[1]), "ee_z_m": float(ee[2]),
            "cmd_x_m": float(cmd_pos[0]), "cmd_y_m": float(cmd_pos[1]), "cmd_z_m": float(cmd_pos[2]),
            "nom_x_m": float(nom_pt[0]), "nom_y_m": float(nom_pt[1]), "nom_z_m": float(nom_pt[2]),
            "lateral_deviation_mm": lat_dev_mm,
            "envelope_excess_mm": env_excess_mm,
            "ee_speed_m_s": float(np.linalg.norm(ee_vel)),
            "cmd_accel_norm_m_s2": float(np.linalg.norm(cmd_accel)),
            "progress_debt_s": float(progress_debt),
            "fault_code": active_fault(t),
        }
        for k, v in vals.items():
            rec[k].append(v)

    arrays = {k: np.asarray(v) for k, v in rec.items()}
    arrays["q_rad"] = np.asarray(q_traj)
    summary = {
        "samples": int(len(arrays["t_s"])),
        "max_lateral_deviation_mm": float(arrays["lateral_deviation_mm"].max()),
        "mean_lateral_deviation_mm": float(arrays["lateral_deviation_mm"].mean()),
        "max_envelope_violation_mm": float(arrays["envelope_excess_mm"].max()),
        "envelope_violation_samples": int(np.sum(arrays["envelope_excess_mm"] > 1.0)),
        "peak_ee_speed_m_s": float(arrays["ee_speed_m_s"].max()),
        "peak_cmd_accel_m_s2": float(arrays["cmd_accel_norm_m_s2"].max()),
        "max_progress_debt_s": float(arrays["progress_debt_s"].max()),
        "dropped_chunks_observed": int(dropped_chunks),
        "clamped_or_rejected_chunks": int(rejected_or_clamped_chunks),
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
                    *[arrays[k][i].item() if hasattr(arrays[k][i], "item") else arrays[k][i] for k in scalar_keys],
                    *arrays["q_rad"][i].tolist(),
                ])


def render_media(model: mujoco.MjModel, runs: dict, summaries: dict, image_dir: Path, video_dir: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    font_path = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    fonts = {s: ImageFont.truetype(font_path, s) for s in (13, 14, 15, 16, 18, 20, 22, 27)}
    colors = {"unguarded": (255, 132, 96), "guarded": (66, 221, 206)}
    W, H, PW, PH = 1280, 720, 620, 378

    renderer = mujoco.Renderer(model, height=PH, width=PW)
    cam = mujoco.MjvCamera()
    mujoco.mjv_defaultCamera(cam)
    cam.lookat[:] = [0.38, 0.02, 0.25]
    cam.distance, cam.azimuth, cam.elevation = 0.98, 128, -26
    opt = mujoco.MjvOption()
    opt.sitegroup[:] = 0
    rdata = mujoco.MjData(model)

    ref_curve = np.array([nominal_curve(float(ph)) for ph in np.linspace(0.0, 8.0, 44)])

    def add_sphere(pos, radius, rgba):
        scn = renderer.scene
        if scn.ngeom >= scn.maxgeom:
            return
        mujoco.mjv_initGeom(
            scn.geoms[scn.ngeom], mujoco.mjtGeom.mjGEOM_SPHERE,
            np.array([radius, 0, 0], dtype=np.float64), np.asarray(pos, dtype=np.float64),
            np.eye(3).ravel(), np.asarray(rgba, dtype=np.float32),
        )
        scn.ngeom += 1

    def panel_image(method: str, idx: int) -> Image.Image:
        arr = runs[method]
        rdata.qpos[:] = arr["q_rad"][idx]
        mujoco.mj_forward(model, rdata)
        renderer.update_scene(rdata, camera=cam, scene_option=opt)
        for pt in ref_curve:
            add_sphere(pt, 0.0038, [0.95, 0.88, 0.58, 0.55])
        rgb = np.array(colors[method]) / 255.0
        for j in range(max(0, idx - 450), idx + 1, 15):
            add_sphere([arr["ee_x_m"][j], arr["ee_y_m"][j], arr["ee_z_m"][j]], 0.0042, [*rgb, 0.85])
        return Image.fromarray(renderer.render())

    fault_labels = {
        "NONE": "正常动作块流 (5 Hz)",
        "BOUNDARY_JUMP": f"故障注入 #1：块边界 +{FAULT1_NORM_MM} mm 跳变",
        "ENVELOPE_EXCURSION": f"故障注入 #2：越出安全包络墙 (+{FAULT2_EXCURSION_MM} mm)",
        "CHUNK_DROPOUT": f"故障注入 #3：推理卡顿丢块 {FAULT3_DROPOUT_MS} ms",
        "VELOCITY_SPIKE": f"故障注入 #4：高倍速突刺块 (至 +{FAULT4_NORM_MM} mm)",
    }

    chart = (74, 578, 1218, 676)
    ymax = 190.0
    total_frames = round(DURATION * 30)
    poster_frame = round(4.05 * 30)
    video_path = video_dir / "bridge-comparison.mp4"
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-", "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(video_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        n_samples = len(runs["unguarded"]["t_s"])
        for frame in range(total_frames):
            idx = min(round((frame + 1) * n_samples / total_frames) - 1, n_samples - 1)
            t_now = float(runs["unguarded"]["t_s"][idx])
            f_code = str(runs["unguarded"]["fault_code"][idx])
            canvas = Image.new("RGB", (W, H), (10, 16, 25))
            draw = ImageDraw.Draw(canvas)
            draw.text((20, 8), "VLA 桥接执行层故障注入：无护栏直通 vs 无真值先验安全护栏", font=fonts[27], fill=(237, 243, 250))
            draw.text(
                (22, 47),
                f"5 Hz 策略替身 → 500 Hz MuJoCo 力矩伺服  ·  当前：{fault_labels[f_code]}",
                font=fonts[15], fill=(255, 195, 125) if f_code != "NONE" else (165, 182, 204),
            )
            draw.text((1136, 14), f"{t_now:05.2f} / {DURATION:.0f} s", font=fonts[16], fill=(201, 215, 232))

            for p_i, method in enumerate(("unguarded", "guarded")):
                x0 = 14 + p_i * 632
                canvas.paste(panel_image(method, idx), (x0, 76))
                draw = ImageDraw.Draw(canvas)
                s = summaries[method]
                arr = runs[method]
                is_ug = method == "unguarded"
                title = "无护栏直通：分块线性插值" if is_ug else "有护栏桥接：包络裁剪 + 状态连续滤波"
                draw.rounded_rectangle((x0 + 12, 88, x0 + 368, 121), radius=6, fill=(13, 24, 35))
                draw.text((x0 + 22, 90), title, font=fonts[18], fill=colors[method])

                breach = float(arr["envelope_excess_mm"][idx]) > 1.0
                b_txt = f"包络越界 +{arr['envelope_excess_mm'][idx]:.0f} mm" if breach else ("无包络检查" if is_ug else "包络安全 · C1 连续")
                b_bg = (96, 28, 30) if breach else ((32, 44, 60) if is_ug else (16, 56, 54))
                draw.rounded_rectangle((x0 + 420, 88, x0 + 608, 121), radius=6, fill=b_bg)
                draw.text((x0 + 432, 92), b_txt, font=fonts[15], fill=(255, 198, 188) if breach else colors[method])

                dev_now = float(arr["lateral_deviation_mm"][idx])
                spd_now = float(arr["ee_speed_m_s"][idx])
                draw.text((x0 + 16, 462), f"路径侧向偏差  {dev_now:5.1f} mm   ·   末端速度  {spd_now:.2f} m/s", font=fonts[20], fill=colors[method])
                draw.text(
                    (x0 + 16, 494),
                    f"实时进度债  {arr['progress_debt_s'][idx]:.2f} s   ·   包络违例步数  {s['envelope_violation_samples']}",
                    font=fonts[16], fill=(205, 214, 228),
                )
                draw.text(
                    (x0 + 16, 523),
                    f"全程峰值：侧偏 {s['max_lateral_deviation_mm']:.1f} mm  /  速度 {s['peak_ee_speed_m_s']:.2f} m/s  /  最大进度债 {s['max_progress_debt_s']:.2f} s",
                    font=fonts[14], fill=(148, 168, 192),
                )

            draw.text((20, 554), "相对标称路径侧向偏差 / mm  （浅橙色带＝4 段确定性故障注入窗口）", font=fonts[14], fill=(162, 180, 202))
            for f_item in FAULT_SCHEDULE:
                w0, w1 = f_item["window_s"]
                fx0 = chart[0] + w0 / DURATION * (chart[2] - chart[0])
                fx1 = chart[0] + w1 / DURATION * (chart[2] - chart[0])
                draw.rectangle((fx0, chart[1], fx1, chart[3]), fill=(28, 28, 34))
            for yv in (0, 50, 100, 150):
                y = chart[3] - yv / ymax * (chart[3] - chart[1])
                draw.line((chart[0], y, chart[2], y), fill=(36, 48, 66), width=1)
                draw.text((34, y - 9), f"{yv:>3d}", font=fonts[13], fill=(142, 160, 183))

            for method in ("unguarded", "guarded"):
                arr = runs[method]
                inds = list(range(0, idx + 1, 6))
                if inds[-1] != idx:
                    inds.append(idx)
                pts = [
                    (
                        chart[0] + arr["t_s"][j] / DURATION * (chart[2] - chart[0]),
                        chart[3] - min(ymax, float(arr["lateral_deviation_mm"][j])) / ymax * (chart[3] - chart[1]),
                    )
                    for j in inds
                ]
                if len(pts) > 1:
                    draw.line(pts, fill=colors[method], width=3)

            for tv in (0, 2, 4, 6, 8, 10):
                tx = chart[0] + tv / DURATION * (chart[2] - chart[0])
                draw.text((tx - 6, 678), f"{tv}s", font=fonts[13], fill=(142, 160, 183))
            draw.text(
                (20, 699),
                "半透明红板＝工作空间安全墙 (y = +0.16 m)  ·  金点＝参考轨迹  ·  有护栏侧仅使用动作块与包络边界，不读取参考轨迹",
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
    for method, guarded in (("unguarded", False), ("guarded", True)):
        runs[method], summaries[method] = simulate(model, guarded=guarded)
        print(method, json.dumps(summaries[method], ensure_ascii=False), flush=True)

    csv_hz = round(1.0 / (DT * CSV_STRIDE))
    metadata = {
        "schema_version": 2,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "experiment": "VLA-to-servo execution bridge evaluation under deterministic action-chunk fault injection (oracle-free guarded bridge)",
        "execution": "mujoco_torque_servo_500hz_with_5hz_chunk_stub",
        "servo_dt_s": DT,
        "csv_sample_hz": csv_hz,
        "chunk_period_s": CHUNK_PERIOD_S,
        "chunk_horizon_steps": CHUNK_HORIZON_STEPS,
        "duration_s": DURATION,
        "workspace_envelope_m": {"min": ENVELOPE_MIN.tolist(), "max": ENVELOPE_MAX.tolist()},
        "guard_limits": {
            "max_cmd_speed_m_s": MAX_CMD_SPEED_M_S,
            "max_cmd_accel_m_s2": MAX_CMD_ACCEL_M_S2,
            "max_joint_vel_rad_s": MAX_JOINT_VEL_RAD_S,
            "watchdog_timeout_s": WATCHDOG_TIMEOUT_S,
            "max_chunk_jump_m": MAX_CHUNK_JUMP_M,
        },
        "progress_debt_definition": "Instantaneous schedule lag (t - t_matched) against delivered clamped policy waypoints (0 s during synchronized tracking; excludes any oracle ground-truth curve).",
        "fault_schedule": FAULT_SCHEDULE,
        "scope": "Evaluates execution-layer envelope enforcement, boundary C1 continuity, and dropout handling under a deterministic policy stub; does not measure VLA policy task success rate.",
        "versions": {
            "python": platform.python_version(),
            "mujoco": mujoco.__version__,
            "numpy": np.__version__,
        },
        "generator": {
            "file": "scripts/generate_vla_bridge_showcase.py",
            "sha256": sha256(Path(__file__)),
        },
        "methods": summaries,
    }
    (data_dir / "metrics.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(data_dir / "trajectory.csv", runs)
    (data_dir / "README.md").write_text(
        "# VLA-to-Servo Bridge Fault-Injection Showcase\n\n"
        "Generated by `scripts/generate_vla_bridge_showcase.py`.\n\n"
        f"- **Architecture**: {round(1/CHUNK_PERIOD_S)} Hz ({round(CHUNK_PERIOD_S*1000)} ms, {CHUNK_HORIZON_STEPS}-step) "
        f"deterministic action-chunk stub driving a {round(1/DT)} Hz MuJoCo torque-controlled 6-DOF manipulator "
        f"(CSV logged at {csv_hz} Hz).\n"
        "- **Oracle-Free Guard**: Guarded mode inspects only incoming policy waypoints, workspace box, "
        "kinematic bounds, and watchdog timeout — it never reads the ground-truth `nominal_curve`.\n"
        "- **Injected Faults**:\n"
        + "".join(f"  - `{f['name']}` ({f['window_s'][0]:.2f}–{f['window_s'][1]:.2f} s): {f['desc']}.\n" for f in FAULT_SCHEDULE)
        + "- **Scope**: Isolates execution-layer safety envelope and C1 boundary continuity; policy perception/reasoning "
        "accuracy is out of scope.\n",
        encoding="utf-8",
    )
    if not args.simulate_only:
        render_media(model, runs, summaries, image_dir, video_dir)
    print("Outputs written to:", data_dir, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
