#!/usr/bin/env python3
"""MuJoCo absolute-accuracy calibration showcase for a 6-DOF industrial arm.

Pipeline
--------
1. A UR5e-like 6R arm is built in MuJoCo from *true* modified-DH parameters that
   differ from the nominal CAD model by realistic manufacturing/assembly errors.
2. A laser tracker measures three retro-reflectors on a rigid tool plate at 40
   calibration poses, once without payload and once with a 4 kg payload.
3. Joint compliance is identified from the load differential (geometry cancels),
   then a compliance-aware geometric calibration is fitted to the same 80
   measurement sets. A rigid geometric fit is the strict ablation baseline.
4. Both models are validated on 20 independent poses under 0/2/4 kg payloads.

Run:
    python3 scripts/generate_calibration_showcase.py --simulate-only
    MUJOCO_GL=egl python3 scripts/generate_calibration_showcase.py

Outputs (under public/):
    assets/data/absolute-accuracy-calibration/{metrics.json,calibration-poses.csv,
        validation.csv,parameters.csv,compliance.csv,singular-values.csv,README.md}
    assets/img/projects/absolute-accuracy-calibration/{poster.webp,*.webp}
    assets/videos/absolute-accuracy-calibration/demo.mp4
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
from PIL import Image, ImageDraw, ImageFont
from scipy.optimize import least_squares, nnls
from scipy.spatial.transform import Rotation

SLUG = "absolute-accuracy-calibration"
SEED_POSES = 20261130
SEED_MEAS = 20261101
SEED_VAL = 20261131
SEED_ETA = 20261103

N_CAL = 40
N_VAL = 20
N_CANDIDATES = 500
LOAD_CAL_KG = 4.0
LOAD_VAL_KG = (0.0, 2.0, 4.0)
OUTLIER_FRACTION = 0.01
OUTLIER_MAGNITUDE_M = 0.0006
ETA_SIGMA_DEG = 0.006
TRACKER_SIGMA_BASE_M = 15e-6
TRACKER_SIGMA_PER_M = 6e-6

# UR5e-like nominal modified-DH parameters.  Each joint i uses
# T_i = Tx(a_{i-1}) Rx(alpha_{i-1}) Rz(theta_i) Tz(d_i).
A0 = np.array([0.0, 0.0, -0.425, -0.3922, 0.0, 0.0])
AL0 = np.array([0.0, np.pi / 2, 0.0, 0.0, np.pi / 2, -np.pi / 2])
D0 = np.array([0.1625, 0.0, 0.0, 0.1333, 0.0997, 0.0996])
TH0 = np.zeros(6)

# Deterministic "true" parameter deviations (manufacturing + assembly errors),
# deliberately larger than a calibrated arm but typical of an uncalibrated 1 m
# class industrial robot: link lengths 0.1-0.8 mm, joint zero offsets 0.10-0.22
# deg, axis twists 0.04-0.12 deg.
TRUE_DA_MM = np.array([0.3, -0.6, 0.8, -0.45, 0.2, -0.1])
TRUE_DD_MM = np.array([-0.2, 0.25, -0.1, 0.5, -0.3, 0.3])
TRUE_DALPHA_DEG = np.array([0.04, -0.10, 0.06, -0.04, 0.12, -0.08])
TRUE_DTHETA_DEG = np.array([0.12, -0.20, 0.15, -0.22, 0.14, -0.10])

QMIN = np.array([-2.8, -2.6, -2.6, -3.0, -3.0, -3.0])
QMAX = np.array([2.8, 0.2, 2.6, 3.0, 3.0, 3.0])

TOOL_OFFSET_M = 0.09
REFLECTOR_RADIUS_M = 0.055
REFLECTORS = np.array(
    [
        [REFLECTOR_RADIUS_M, 0.0, 0.0],
        [REFLECTOR_RADIUS_M * np.cos(2 * np.pi / 3), REFLECTOR_RADIUS_M * np.sin(2 * np.pi / 3), 0.0],
        [REFLECTOR_RADIUS_M * np.cos(4 * np.pi / 3), REFLECTOR_RADIUS_M * np.sin(4 * np.pi / 3), 0.0],
    ]
)

LINK_MASSES = np.array([4.0, 5.0, 4.0, 2.5, 1.6, 0.8])
TOOL_MASS = 0.6
TOOL_COM = np.array([0.0, 0.0, 0.045])
PAYLOAD_COM = np.array([0.0, 0.0, 0.145])

# Lumped joint stiffness.  Joint 1 (vertical axis) and joint 6 (tool axis) do
# not see a gravity moment in this setup, so they are not identified.
K_TRUE = np.array([8.0e4, 5.0e4, 3.5e4, 2.0e4, 1.2e4, 8.0e3])
K_RIGID = 1.0e12

# Parameter scaling for SVD, LM and reporting: length in mm, angle in 0.01 deg.
PARAM_SCALES = np.tile([1e-3, np.deg2rad(0.01), 1e-3, np.deg2rad(0.01)], 6)

TRACKER_POS = np.array([1.55, 1.25, 1.50])
CAM_LOOKAT = np.array([-0.20, 0.0, 0.62])

# --- media -----------------------------------------------------------------
W, H = 1280, 720
PNL_W, PNL_H = 760, 570
FONT_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"

C_BG = (10, 16, 25)
C_PANEL = (15, 23, 34)
C_PANEL2 = (19, 29, 42)
C_GRID = (38, 52, 70)
C_TEXT = (237, 243, 250)
C_MUTED = (154, 172, 194)
C_DIM = (108, 126, 148)
C_BLUE = (51, 140, 237)
C_ORANGE = (231, 102, 36)
C_AQUA = (0, 168, 136)
C_RED = (235, 98, 99)
C_YELLOW = (210, 142, 5)
C_WHITE = (245, 249, 253)
STAGE_COLORS = {"nominal": C_BLUE, "rigid": C_ORANGE, "compliant": C_AQUA}
STAGE_CN = {"nominal": "名义模型", "rigid": "刚性几何标定", "compliant": "几何 + 柔顺补偿"}
STAGE_SHORT = {"nominal": "名义", "rigid": "几何", "compliant": "柔顺"}
FPS = 30


# ---------------------------------------------------------------------------
# Kinematics
# ---------------------------------------------------------------------------
def T_mdh(a: float, alpha: float, d: float, theta: float) -> np.ndarray:
    ca, sa = np.cos(alpha), np.sin(alpha)
    ct, st = np.cos(theta), np.sin(theta)
    return np.array(
        [
            [ct, -st, 0.0, a],
            [st * ca, ct * ca, -sa, -d * sa],
            [st * sa, ct * sa, ca, d * ca],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=float,
    )


def fk(params, q: np.ndarray, tool: np.ndarray | None = None) -> np.ndarray:
    a, alpha, d, theta = params
    T = np.eye(4)
    for i in range(6):
        T = T @ T_mdh(a[i], alpha[i], d[i], theta[i] + q[i])
    return T @ tool if tool is not None else T


TOOL_T = np.eye(4)
TOOL_T[2, 3] = TOOL_OFFSET_M


def reflector_points(params, q: np.ndarray) -> np.ndarray:
    T = fk(params, q, TOOL_T)
    return (T[:3, :3] @ REFLECTORS.T).T + T[:3, 3]


def tcp_point(params, q: np.ndarray) -> np.ndarray:
    return fk(params, q, TOOL_T)[:3, 3]


def true_params():
    return (
        A0 + TRUE_DA_MM * 1e-3,
        AL0 + np.deg2rad(TRUE_DALPHA_DEG),
        D0 + TRUE_DD_MM * 1e-3,
        TH0 + np.deg2rad(TRUE_DTHETA_DEG),
    )


NOMINAL = (A0.copy(), AL0.copy(), D0.copy(), TH0.copy())


def pack(params) -> np.ndarray:
    return np.concatenate(params)


def unpack(x: np.ndarray):
    return [x[0:6].copy(), x[6:12].copy(), x[12:18].copy(), x[18:24].copy()]


def sample_q(rng: np.random.Generator, n: int) -> np.ndarray:
    return rng.uniform(QMIN, QMAX, size=(n, 6))


# ---------------------------------------------------------------------------
# Gravity model (lumped, quasi-static)
# ---------------------------------------------------------------------------
def link_frames(params, q: np.ndarray):
    a, alpha, d, theta = params
    T = np.eye(4)
    frames = [T.copy()]
    for i in range(6):
        T = T @ T_mdh(a[i], alpha[i], d[i], theta[i] + q[i])
        frames.append(T.copy())
    return frames


def gravity_torque(params, q: np.ndarray, payload_kg: float = 0.0) -> np.ndarray:
    """Gravity generalized force -dV/dq at zero velocity.

    The same lumped mass/COM model is used for the plant and for the
    controller's compliance prediction.  It is cross-checked against MuJoCo's
    qfrc_bias in `check_mujoco_consistency`.
    """

    def potential(qq: np.ndarray) -> float:
        frames = link_frames(params, qq)
        value = 0.0
        for i in range(6):
            com = 0.5 * (frames[i][:3, 3] + frames[i + 1][:3, 3])
            value += LINK_MASSES[i] * 9.81 * com[2]
        T = fk(params, qq, TOOL_T)
        tool_com = T[:3, :3] @ TOOL_COM + T[:3, 3]
        value += TOOL_MASS * 9.81 * tool_com[2]
        if payload_kg > 0.0:
            payload_pos = T[:3, :3] @ PAYLOAD_COM + T[:3, 3]
            value += payload_kg * 9.81 * payload_pos[2]
        return value

    tau = np.zeros(6)
    for i in range(6):
        dq = np.zeros(6)
        dq[i] = 1e-6
        tau[i] = -(potential(q + dq) - potential(q - dq)) / (2e-6)
    return tau


def deflected_q(
    params,
    q_cmd: np.ndarray,
    stiffness: np.ndarray,
    payload_kg: float = 0.0,
    eta: np.ndarray | None = None,
    iterations: int = 8,
) -> np.ndarray:
    """Quasi-static joint angle: q_cmd + tau_g(q)/K (+ repeatability error)."""
    q_true = q_cmd.copy()
    for _ in range(iterations):
        q_true = q_cmd + gravity_torque(params, q_true, payload_kg) / stiffness
    if eta is not None:
        q_true = q_true + eta
    return q_true


# ---------------------------------------------------------------------------
# MuJoCo scene
# ---------------------------------------------------------------------------
def _fmt(values) -> str:
    return " ".join(f"{float(v):.12f}" for v in values)


def _xf(T: np.ndarray):
    pos = T[:3, 3]
    quat = Rotation.from_matrix(T[:3, :3]).as_quat()
    return pos, np.array([quat[3], quat[0], quat[1], quat[2]])


def _tracker_xml() -> str:
    x, y, z = TRACKER_POS
    head = TRACKER_POS
    leg_top = np.array([x, y, z - 0.22])
    legs = []
    for angle in np.deg2rad([0.0, 120.0, 240.0]):
        foot = np.array([x + 0.28 * np.cos(angle), y + 0.28 * np.sin(angle), 0.0])
        legs.append(
            f'<geom type="capsule" fromto="{_fmt(leg_top)} {_fmt(foot)}" size="0.017" '
            'rgba=".16 .19 .24 1"/>'
        )
    return f"""
    <body name="tracker" pos="0 0 0">
      {''.join(legs)}
      <geom type="cylinder" fromto="{_fmt([x, y, z - 1.2])} {_fmt(head)}" size="0.032" rgba=".19 .23 .29 1"/>
      <geom type="box" size="0.09 0.065 0.08" pos="{_fmt(head)}" rgba=".24 .28 .35 1"/>
      <geom type="cylinder" pos="{_fmt(head + [0, 0, 0.075])}" size="0.045 0.055" rgba=".32 .38 .47 1"/>
      <site name="tracker_head" pos="{_fmt(head + [0, 0, 0.10])}" size="0.012" rgba=".95 .35 .25 1"/>
    </body>
    """


def build_mjcf(params) -> str:
    a, alpha, d, theta = params

    tool_body = f"""
      <body name="tool" pos="0 0 {TOOL_OFFSET_M:.6f}">
        <geom name="tool_plate" type="cylinder" size="0.075 0.009" rgba=".30 .38 .48 1"/>
        <inertial pos="{_fmt(TOOL_COM)}" mass="{TOOL_MASS}" diaginertia="0.0012 0.0012 0.0016"/>
        <site name="tcp" pos="0 0 0" size="0.009" rgba=".20 .85 .95 1"/>
        <geom name="ref0" type="sphere" pos="{_fmt(REFLECTORS[0])}" size="0.009" rgba=".95 .93 .82 1"/>
        <geom name="ref1" type="sphere" pos="{_fmt(REFLECTORS[1])}" size="0.009" rgba=".95 .93 .82 1"/>
        <geom name="ref2" type="sphere" pos="{_fmt(REFLECTORS[2])}" size="0.009" rgba=".95 .93 .82 1"/>
        <site name="r0" pos="{_fmt(REFLECTORS[0])}" size="0.006"/>
        <site name="r1" pos="{_fmt(REFLECTORS[1])}" size="0.006"/>
        <site name="r2" pos="{_fmt(REFLECTORS[2])}" size="0.006"/>
        <body name="payload" pos="{_fmt(PAYLOAD_COM)}">
          <geom name="payload_geom" type="cylinder" size="0.038 0.062" rgba=".95 .55 .18 1"/>
        </body>
      </body>
    """

    inner = tool_body
    for i in range(5, -1, -1):
        # Relative transform from body i to body i+1 uses the *next* link's
        # modified-DH parameters (the joint-i frame rotates about its own z).
        if i < 5:
            next_T = T_mdh(a[i + 1], alpha[i + 1], d[i + 1], theta[i + 1])
        else:
            next_T = TOOL_T
        next_pos = next_T[:3, 3]
        length = float(np.linalg.norm(next_pos))
        body_pos, body_quat = _xf(T_mdh(a[i], alpha[i], d[i], theta[i]))
        com = 0.5 * next_pos
        # Link masses are lumped at the geometric midpoint.  Visual geometry is
        # intentionally simple but recognizable as an industrial 6R arm.
        if length > 0.02:
            radius = 0.048 if i in (1, 2) else (0.038 if i == 3 else 0.030)
            link_geom = (
                f'<geom type="capsule" fromto="0 0 0 {_fmt(next_pos)}" '
                f'size="{radius:.3f}" material="{"arm_light" if i % 2 else "arm_dark"}"/>'
            )
        else:
            link_geom = '<geom type="sphere" size="0.058" material="joint_accent"/>'
        joint_housing = (
            f'<geom type="cylinder" pos="0 0 0" size="0.052 0.032" material="joint_accent"/>'
        )
        inner = (
            f'<body name="link{i + 1}" pos="{_fmt(body_pos)}" quat="{_fmt(body_quat)}">'
            f'<joint name="j{i + 1}" axis="0 0 1" type="hinge" '
            f'range="{QMIN[i]:.4f} {QMAX[i]:.4f}" damping="1.2" armature="0.05"/>'
            f"{link_geom}{joint_housing}"
            f'<inertial pos="{_fmt(com)}" mass="{LINK_MASSES[i]}" '
            f'diaginertia="0.020 0.020 0.008"/>'
            f"{inner}</body>"
        )

    return f"""<mujoco model="calibration_cell">
  <compiler angle="radian" autolimits="true"/>
  <option timestep="0.002" integrator="implicitfast" gravity="0 0 -9.81" cone="elliptic"/>
  <visual>
    <global offwidth="1280" offheight="720"/>
    <quality shadowsize="2048"/>
    <headlight ambient=".40 .40 .44" diffuse=".72 .72 .76" specular=".26 .26 .30"/>
    <rgba haze=".045 .065 .095 1"/>
  </visual>
  <asset>
    <texture name="floor_tex" type="2d" builtin="checker" rgb1=".085 .105 .135" rgb2=".105 .128 .160"
             width="256" height="256"/>
    <material name="floor" texture="floor_tex" texrepeat="10 10" reflectance=".06"/>
    <material name="arm_dark" rgba=".20 .25 .32 1" specular=".45" shininess=".45"/>
    <material name="arm_light" rgba=".66 .71 .78 1" specular=".50" shininess=".50"/>
    <material name="joint_accent" rgba=".16 .47 .72 1" specular=".55" shininess=".55"/>
    <material name="fence" rgba=".12 .16 .21 1"/>
  </asset>
  <worldbody>
    <light pos="1.8 -1.6 2.8" dir="-0.35 0.30 -0.88" diffuse=".85 .86 .90" castshadow="true"/>
    <light pos="-1.8 1.2 2.2" dir="0.38 -0.28 -0.88" diffuse=".34 .37 .43" castshadow="false"/>
    <geom type="plane" size="5 5 0.05" material="floor"/>
    <body name="pedestal">
      <geom type="cylinder" fromto="0 0 0 0 0 0.1625" size="0.095" material="arm_dark"/>
      <geom type="cylinder" pos="0 0 0.008" size="0.16 0.012" rgba=".14 .18 .24 1"/>
    </body>
    {_tracker_xml()}
    {inner}
  </worldbody>
</mujoco>
"""


class MujocoRobot:
    def __init__(self, params):
        self.xml = build_mjcf(params)
        self.model = mujoco.MjModel.from_xml_string(self.xml)
        self.data = mujoco.MjData(self.model)
        self.site_ids = {
            name: mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SITE, name)
            for name in ("tcp", "r0", "r1", "r2", "tracker_head")
        }
        self.payload_geom = mujoco.mj_name2id(
            self.model, mujoco.mjtObj.mjOBJ_GEOM, "payload_geom"
        )

    def set_q(self, q: np.ndarray) -> None:
        self.data.qpos[:6] = q
        mujoco.mj_forward(self.model, self.data)

    def site_pos(self, name: str) -> np.ndarray:
        return self.data.site_xpos[self.site_ids[name]].copy()

    def reflector_points(self, q: np.ndarray) -> np.ndarray:
        self.set_q(q)
        return np.array([self.site_pos(f"r{k}") for k in range(3)])

    def tcp(self, q: np.ndarray) -> np.ndarray:
        self.set_q(q)
        return self.site_pos("tcp")

    def tracker_head(self) -> np.ndarray:
        return self.site_pos("tracker_head")

    def set_payload_visible(self, visible: bool) -> None:
        alpha = 1.0 if visible else 0.0
        self.model.geom_rgba[self.payload_geom, 3] = alpha

    def close(self) -> None:
        pass


# ---------------------------------------------------------------------------
# Measurement simulation
# ---------------------------------------------------------------------------
def measure_campaigns(robot: MujocoRobot, true, qs_cal, loads, seeds):
    """Return measured reflector points for each load and the true joint angles."""
    campaigns = {}
    for load, seed in zip(loads, seeds):
        rng = np.random.default_rng(seed)
        eta_sigma = np.deg2rad(ETA_SIGMA_DEG)
        measured = []
        true_q = []
        outlier_flags = []
        for q_cmd in qs_cal:
            eta = rng.normal(0.0, eta_sigma, 6)
            q_true = deflected_q(true, q_cmd, K_TRUE, load, eta)
            points = robot.reflector_points(q_true)
            tracker = robot.tracker_head()
            pts = np.empty_like(points)
            flags = []
            for k in range(3):
                distance = float(np.linalg.norm(points[k] - tracker))
                sigma = TRACKER_SIGMA_BASE_M + TRACKER_SIGMA_PER_M * distance
                pts[k] = points[k] + rng.normal(0.0, sigma, 3)
                is_outlier = rng.random() < OUTLIER_FRACTION
                if is_outlier:
                    direction = rng.normal(0.0, 1.0, 3)
                    direction /= max(1e-12, np.linalg.norm(direction))
                    pts[k] += direction * rng.uniform(0.5, 1.0) * OUTLIER_MAGNITUDE_M
                flags.append(bool(is_outlier))
            measured.append(pts)
            true_q.append(q_true)
            outlier_flags.append(flags)
        campaigns[float(load)] = {
            "measured": np.array(measured),
            "true_q": np.array(true_q),
            "outliers": outlier_flags,
        }
    return campaigns


# ---------------------------------------------------------------------------
# Pose selection
# ---------------------------------------------------------------------------
def numerical_jacobian(params, qs, eps_m=1e-6, eps_r=1e-6) -> np.ndarray:
    base = np.concatenate([reflector_points(params, q).reshape(-1) for q in qs])
    J = np.zeros((len(base), 24))
    for j in range(6):
        for k, step in enumerate([eps_m, eps_r, eps_m, eps_r]):
            pert = [x.copy() for x in params]
            pert[k][j] += step
            points = np.concatenate([reflector_points(tuple(pert), q).reshape(-1) for q in qs])
            J[:, 4 * j + k] = (points - base) / step
    return J


def scaled_jacobian(params, qs) -> np.ndarray:
    return numerical_jacobian(params, qs) * PARAM_SCALES[None, :]


def select_poses(nominal, rng) -> tuple[np.ndarray, dict]:
    candidates = []
    while len(candidates) < N_CANDIDATES:
        batch = sample_q(rng, N_CANDIDATES)
        for q in batch:
            p = tcp_point(nominal, q)
            if -0.9 < p[0] < 1.1 and -1.1 < p[1] < 1.1 and 0.25 < p[2] < 1.35:
                candidates.append(q)
        if len(candidates) > 4 * N_CANDIDATES:
            break
    candidates = np.array(candidates[:N_CANDIDATES])

    per_pose = [scaled_jacobian(nominal, [q]) / np.sqrt(3.0) for q in candidates]
    selected: list[int] = []
    M = 1e-8 * np.eye(24)
    for _ in range(N_CAL):
        best_idx = -1
        best_score = -np.inf
        for idx, J in enumerate(per_pose):
            if idx in selected:
                continue
            sign, logdet = np.linalg.slogdet(M + J.T @ J)
            if sign > 0 and logdet > best_score:
                best_score = logdet
                best_idx = idx
        selected.append(best_idx)
        J = per_pose[best_idx]
        M = M + J.T @ J

    qs = np.array([candidates[i] for i in selected])
    J = scaled_jacobian(nominal, qs)
    S = np.linalg.svd(J, compute_uv=False)
    rank = int(np.sum(S > 1e-6 * S[0]))
    info = {
        "candidates": int(len(candidates)),
        "selected": int(len(qs)),
        "criterion": "greedy D-optimal (max log det of scaled J^T J)",
        "singular_values_scaled": [float(v) for v in S],
        "rank": rank,
        "condition_number_retained": float(S[0] / S[rank - 1]),
    }
    return qs, info


def select_validation_poses(nominal, qs_cal, rng) -> np.ndarray:
    qs = []
    while len(qs) < N_VAL:
        q = sample_q(rng, 1)[0]
        p = tcp_point(nominal, q)
        if not (-0.9 < p[0] < 1.1 and -1.1 < p[1] < 1.1 and 0.25 < p[2] < 1.35):
            continue
        if min(float(np.linalg.norm(q - c)) for c in qs_cal) < 0.35:
            continue
        if qs and min(float(np.linalg.norm(q - c)) for c in qs) < 0.25:
            continue
        qs.append(q)
    return np.array(qs)


# ---------------------------------------------------------------------------
# Identification
# ---------------------------------------------------------------------------
def fit_geometry(qs, measured_by_load, loads, use_compliance, stiffness):
    qs_all = np.concatenate([qs for _ in loads])
    meas_all = np.vstack([measured_by_load[load] for load in loads])
    load_all = np.concatenate([np.full(len(qs), load) for load in loads])

    def residual(x):
        params = unpack(x)
        out = []
        for q, m, load in zip(qs_all, meas_all, load_all):
            q_model = q
            if use_compliance:
                q_model = q + gravity_torque(params, q, load) / stiffness
            out.append((reflector_points(params, q_model) - m).reshape(-1))
        return np.concatenate(out)

    sol = least_squares(
        residual,
        pack(NOMINAL),
        method="trf",
        loss="huber",
        f_scale=2.0e-4,
        x_scale=PARAM_SCALES,
        max_nfev=400,
    )
    residuals = residual(sol.x)
    return unpack(sol.x), {
        "cost": float(sol.cost),
        "nfev": int(sol.nfev),
        "residual_rms_mm": float(np.sqrt(np.mean(residuals**2)) * 1e3),
        "optimality": float(sol.optimality),
    }


def fit_compliance(nominal, qs_cal, meas0, meas4):
    rows = []
    rhs = []
    for q, m0, m4 in zip(qs_cal, meas0, meas4):
        base = reflector_points(nominal, q)
        dp = (m4 - m0).reshape(-1)
        Jp = np.zeros((9, 6))
        eps = 1e-6
        for i in range(6):
            qq = q.copy()
            qq[i] += eps
            Jp[:, i] = (reflector_points(nominal, qq) - base).reshape(-1) / eps
        tau_payload = gravity_torque(nominal, q, LOAD_CAL_KG) - gravity_torque(nominal, q, 0.0)
        rows.append(Jp * tau_payload[None, :])
        rhs.append(dp)

    A = np.vstack(rows)
    b = np.concatenate(rhs)
    column_norm = np.linalg.norm(A, axis=0)
    active = column_norm > 1e-12
    column_scale = np.maximum(column_norm, 1e-12)
    A_scaled = A / column_scale
    beta_scaled, _ = nnls(A_scaled, b)
    beta = beta_scaled / column_scale
    stiffness = np.where(beta > 1e-9, 1.0 / np.maximum(beta, 1e-12), np.inf)
    residual = b - A @ beta
    condition = (
        float(np.linalg.cond(A_scaled[:, active])) if int(active.sum()) > 1 else None
    )
    return stiffness, {
        "residual_rms_mm": float(np.sqrt(np.mean(residual**2)) * 1e3),
        "residual_before_rms_mm": float(np.sqrt(np.mean(b**2)) * 1e3),
        "regressor_condition_identifiable": condition,
        "regressor_rank_identifiable": int(active.sum()),
        "identifiable_joints": [i + 1 for i in range(6) if np.isfinite(stiffness[i])],
    }


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def solve_ik(params, target_reflectors, seed, compliance=None):
    def residual(q):
        q_model = q + (compliance(q) if compliance is not None else 0.0)
        return (reflector_points(params, q_model) - target_reflectors).reshape(-1)

    sol = least_squares(
        residual,
        seed,
        bounds=(QMIN, QMAX),
        method="trf",
        xtol=1e-13,
        ftol=1e-13,
        gtol=1e-13,
        max_nfev=400,
    )
    return sol.x, float(np.sqrt(np.mean(sol.fun**2)))


def rotation_error_deg(R_target, R_actual) -> float:
    cosine = (np.trace(R_target.T @ R_actual) - 1.0) / 2.0
    return float(np.rad2deg(np.arccos(np.clip(cosine, -1.0, 1.0))))


def evaluate(true, qs_val, models, stiffness_fit):
    rng = np.random.default_rng(SEED_ETA)
    results = {}
    details = {}
    for load in LOAD_VAL_KG:
        eta = rng.normal(0.0, np.deg2rad(ETA_SIGMA_DEG), size=(len(qs_val), 6))
        stage_errors = {name: {"pos": [], "ori": [], "q_cmd": [], "q_true": []} for name in models}
        for idx, q_seed in enumerate(qs_val):
            q_target = deflected_q(true, q_seed, K_TRUE, load)
            target_refs = reflector_points(true, q_target)
            target_tcp = tcp_point(true, q_target)
            R_target = fk(true, q_target, TOOL_T)[:3, :3]
            for name, params in models.items():
                compliance = None
                if name == "compliant":
                    compliance = lambda q, p=params, ld=load: (
                        gravity_torque(p, q, ld) / stiffness_fit
                    )
                q_cmd, ik_residual = solve_ik(params, target_refs, q_seed, compliance)
                q_true = deflected_q(true, q_cmd, K_TRUE, load, eta[idx])
                pos_error = float(np.linalg.norm(tcp_point(true, q_true) - target_tcp))
                ori_error = rotation_error_deg(
                    R_target, fk(true, q_true, TOOL_T)[:3, :3]
                )
                stage_errors[name]["pos"].append(pos_error)
                stage_errors[name]["ori"].append(ori_error)
                stage_errors[name]["q_cmd"].append(q_cmd)
                stage_errors[name]["q_true"].append(q_true)
                stage_errors[name].setdefault("ik_residual_mm", []).append(ik_residual * 1e3)
                stage_errors[name].setdefault("target_tcp", []).append(target_tcp)
                stage_errors[name].setdefault("target_refs", []).append(target_refs)
        summary = {}
        for name, data in stage_errors.items():
            pos = np.array(data["pos"])
            ori = np.array(data["ori"])
            summary[name] = {
                "position_rms_mm": float(np.sqrt(np.mean(pos**2)) * 1e3),
                "position_max_mm": float(pos.max() * 1e3),
                "position_p95_mm": float(np.percentile(pos, 95) * 1e3),
                "orientation_rms_deg": float(np.sqrt(np.mean(ori**2))),
                "orientation_max_deg": float(ori.max()),
                "ik_residual_rms_mm": float(np.sqrt(np.mean(np.square(data["ik_residual_mm"])))),
            }
        results[float(load)] = summary
        details[float(load)] = stage_errors
    return results, details


def aggregate_methods(results):
    methods = {}
    for name in ("nominal", "rigid", "compliant"):
        per_load = {str(load): results[load][name] for load in LOAD_VAL_KG}
        methods[name] = {"per_load": per_load}
        all_pos = []
        all_ori = []
        for load in LOAD_VAL_KG:
            all_pos.extend([results[load][name]["position_rms_mm"]])
            all_ori.extend([results[load][name]["orientation_rms_deg"]])
        methods[name]["position_rms_mm_mean"] = float(np.mean(all_pos))
        methods[name]["orientation_rms_deg_mean"] = float(np.mean(all_ori))
    return methods


# ---------------------------------------------------------------------------
# Output writing
# ---------------------------------------------------------------------------
def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path: Path, header, rows) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def write_parameters(path: Path, true, rigid, compliant, stiffness) -> None:
    rows = []
    labels = []
    for i in range(6):
        labels += [f"a{i}", f"alpha{i}", f"d{i}", f"theta{i}"]
    nominal = pack(NOMINAL)
    truth = pack(true)
    rigid_x = pack(rigid)
    comp_x = pack(compliant)
    for label, nom, tru, rig, comp in zip(labels, nominal, truth, rigid_x, comp_x):
        rows.append([label, f"{nom:.9f}", f"{tru:.9f}", f"{rig:.9f}", f"{comp:.9f}"])
    write_csv(
        path,
        ["parameter", "nominal", "true", "estimated_rigid", "estimated_compliant"],
        rows,
    )


def write_compliance(path: Path, stiffness) -> None:
    rows = []
    for i in range(6):
        est = "inf" if not np.isfinite(stiffness[i]) else f"{stiffness[i]:.3f}"
        rows.append([i + 1, f"{K_TRUE[i]:.3f}", est, "yes" if np.isfinite(stiffness[i]) else "no"])
    write_csv(path, ["joint", "K_true_Nm_per_rad", "K_identified_Nm_per_rad", "identifiable"], rows)


def write_calibration_csv(path, qs_cal, campaigns, fits, stiffness_fit):
    header = ["campaign", "pose_id", "load_kg"] + [f"q{i + 1}" for i in range(6)]
    for k in range(3):
        header += [f"m{k + 1}{axis}" for axis in "xyz"]
    for model_name in ("rigid", "compliant"):
        for k in range(3):
            header += [f"{model_name}_fit{k + 1}{axis}" for axis in "xyz"]
    rows = []
    for campaign_load in (0.0, LOAD_CAL_KG):
        campaign = campaigns[campaign_load]
        for i, q in enumerate(qs_cal):
            row = ["no_load" if campaign_load == 0.0 else "payload_4kg", i, campaign_load]
            row += [f"{v:.9f}" for v in q]
            row += [f"{v:.9f}" for v in campaign["measured"][i].reshape(-1)]
            for model_name in ("rigid", "compliant"):
                params = fits[model_name]
                q_model = q
                if model_name == "compliant":
                    q_model = q + gravity_torque(params, q, campaign_load) / stiffness_fit
                row += [f"{v:.9f}" for v in reflector_points(params, q_model).reshape(-1)]
            rows.append(row)
    write_csv(path, header, rows)


def write_validation_csv(path, qs_val, details):
    header = ["pose_id", "load_kg"]
    for name in ("nominal", "rigid", "compliant"):
        header += [f"{name}_pos_mm", f"{name}_ori_deg"]
    header += [f"q_gen{i + 1}" for i in range(6)]
    rows = []
    for idx, q in enumerate(qs_val):
        for load in LOAD_VAL_KG:
            row = [idx, load]
            for name in ("nominal", "rigid", "compliant"):
                d = details[load][name]
                row += [f"{d['pos'][idx] * 1e3:.6f}", f"{d['ori'][idx]:.6f}"]
            row += [f"{v:.9f}" for v in q]
            rows.append(row)
    write_csv(path, header, rows)


def write_singular_csv(path, singular_values):
    rows = [[i + 1, f"{v:.12e}"] for i, v in enumerate(singular_values)]
    write_csv(path, ["index", "singular_value_scaled"], rows)


# ---------------------------------------------------------------------------
# Media helpers
# ---------------------------------------------------------------------------
_FONT_CACHE: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}


def font(size: int, bold: bool = False):
    key = (size, bold)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)
    return _FONT_CACHE[key]


def draw_text(draw, xy, text, size, color, bold=False, anchor=None):
    draw.text(xy, text, font=font(size, bold), fill=color, anchor=anchor)


def panel(draw, box, fill=C_PANEL2, outline=C_GRID):
    draw.rounded_rectangle(box, radius=8, fill=fill, outline=outline, width=1)


def smoothstep(a: float) -> float:
    a = float(np.clip(a, 0.0, 1.0))
    return 0.5 - 0.5 * np.cos(np.pi * a)


def lerp_q(q0, q1, a):
    return (1.0 - a) * q0 + a * q1


def _log_map(value, lo, hi, a, b):
    value = max(value, lo)
    return a + (np.log10(value) - np.log10(lo)) / (np.log10(hi) - np.log10(lo)) * (b - a)


def _lin_map(value, lo, hi, a, b):
    return a + (value - lo) / (hi - lo) * (b - a)


def _dashed_line(draw, p0, p1, fill, width=1, dash=5, gap=4):
    x0, y0 = p0
    x1, y1 = p1
    length = np.hypot(x1 - x0, y1 - y0)
    if length < 1:
        return
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    pos = 0.0
    while pos < length:
        end = min(pos + dash, length)
        draw.line((x0 + ux * pos, y0 + uy * pos, x0 + ux * end, y0 + uy * end), fill=fill, width=width)
        pos += dash + gap


def chart_frame(draw, box, title, xlabel="", ylabel=""):
    panel(draw, box, C_PANEL, C_GRID)
    x0, y0, x1, y1 = box
    draw_text(draw, (x0 + 12, y0 + 8), title, 13, C_MUTED, bold=True)
    if xlabel:
        draw_text(draw, ((x0 + x1) / 2, y1 - 6), xlabel, 10, C_DIM, anchor="ms")
    if ylabel:
        draw_text(draw, (x0 + 6, (y0 + y1) / 2), ylabel, 10, C_DIM, anchor="lm")


def draw_cdf(draw, box, errors_by_stage, title, highlight=None):
    x0, y0, x1, y1 = box
    chart_frame(draw, box, title, "位置误差 / mm", "累计占比 / %")
    px0, py0, px1, py1 = x0 + 52, y0 + 34, x1 - 14, y1 - 30
    x_lo, x_hi = 0.04, 10.0
    for frac in (0, 0.25, 0.5, 0.75, 1.0):
        y = _lin_map(frac, 0, 1, py1, py0)
        draw.line((px0, y, px1, y), fill=C_GRID, width=1)
        draw_text(draw, (px0 - 5, y), f"{int(frac * 100)}", 9, C_DIM, anchor="rm")
    for tick in (0.1, 1.0, 10.0):
        x = _log_map(tick, x_lo, x_hi, px0, px1)
        draw.line((x, py0, x, py1), fill=C_GRID, width=1)
        draw_text(draw, (x, py1 + 4), f"{tick:g}", 9, C_DIM, anchor="mt")
    x01 = _log_map(0.1, x_lo, x_hi, px0, px1)
    _dashed_line(draw, (x01, py0), (x01, py1), (80, 100, 126), 1, 4, 4)
    draw_text(draw, (x01 + 4, py0 + 4), "0.1 mm", 9, C_DIM)
    legend_y = py0 + 6
    for idx, (stage, errors) in enumerate(errors_by_stage.items()):
        arr = np.sort(np.asarray(errors) * 1e3)
        ys = np.arange(1, len(arr) + 1) / len(arr)
        color = STAGE_COLORS[stage]
        prev = None
        for xv, yv in zip(arr, ys):
            x = _log_map(xv, x_lo, x_hi, px0, px1)
            y = _lin_map(yv, 0, 1, py1, py0)
            if prev is not None:
                draw.line((prev[0], prev[1], x, prev[1]), fill=color, width=2)
                draw.line((x, prev[1], x, y), fill=color, width=2)
            prev = (x, y)
        # direct label at the 90th percentile
        q90 = float(np.percentile(arr, 90))
        xq = _log_map(q90, x_lo, x_hi, px0, px1)
        yq = _lin_map(0.90, 0, 1, py1, py0)
        draw.ellipse((xq - 3, yq - 3, xq + 3, yq + 3), fill=color)
        dy = -12 if stage != "rigid" else 8
        draw_text(draw, (xq + 5, yq + dy), STAGE_SHORT[stage], 9, C_TEXT)
        # legend row
        ly = legend_y + idx * 16
        draw.line((px1 - 92, ly + 6, px1 - 74, ly + 6), fill=color, width=3)
        draw_text(draw, (px1 - 68, ly), STAGE_SHORT[stage], 9, C_MUTED)
    if highlight:
        draw.rounded_rectangle((px0, py0 - 1, px0 + 4, py1), radius=2, fill=STAGE_COLORS[highlight])


def draw_singular_bars(draw, box, singular_values, rank, title):
    x0, y0, x1, y1 = box
    chart_frame(draw, box, title, "方向序号", "σ（缩放后）")
    px0, py0, px1, py1 = x0 + 58, y0 + 34, x1 - 14, y1 - 30
    n = len(singular_values)
    y_lo, y_hi = 1e-7, 1e-1
    for tick in (1e-7, 1e-5, 1e-3, 1e-1):
        y = _log_map(tick, y_lo, y_hi, py1, py0)
        draw.line((px0, y, px1, y), fill=C_GRID, width=1)
        label = f"1e{int(np.log10(tick))}"
        draw_text(draw, (px0 - 5, y), label, 9, C_DIM, anchor="rm")
    slot = (px1 - px0) / n
    for i, value in enumerate(singular_values):
        color = C_BLUE if i < rank else (110, 120, 136)
        shown = max(float(value), y_lo)
        y = _log_map(shown, y_lo, y_hi, py1, py0)
        bx0 = px0 + i * slot + 2
        bx1 = bx0 + slot - 4
        draw.rectangle((bx0, y, bx1, py1), fill=color)
    for tick in (1, 12, n):
        x = px0 + (tick - 0.5) * slot
        draw_text(draw, (x, py1 + 4), str(tick), 9, C_DIM, anchor="mt")
    draw_text(draw, (px1 - 6, py0 + 6), "22 可辨识", 10, C_BLUE, bold=True, anchor="ra")
    draw_text(draw, (px1 - 6, py0 + 22), "2 零空间", 10, (150, 160, 176), anchor="ra")


def draw_stiffness_bars(draw, box, K_true, K_id, title):
    x0, y0, x1, y1 = box
    chart_frame(draw, box, title)
    px0, px1 = x0 + 58, x1 - 24
    row_h = (y1 - y0 - 46) / 6
    x_lo, x_hi = 1e3, 1e6
    for tick in (1e3, 1e4, 1e5, 1e6):
        x = _log_map(tick, x_lo, x_hi, px0, px1)
        draw.line((x, y0 + 26, x, y1 - 16), fill=C_GRID, width=1)
        draw_text(draw, (x, y1 - 12), f"1e{int(np.log10(tick))}", 8, C_DIM, anchor="mt")
    for j in range(6):
        cy = y0 + 34 + row_h * (j + 0.5)
        draw_text(draw, (x0 + 12, cy), f"J{j + 1}", 10, C_MUTED, anchor="lm")
        true_x = _log_map(K_true[j], x_lo, x_hi, px0, px1)
        identifiable = bool(np.isfinite(K_id[j]))
        true_color = (88, 132, 190) if identifiable else (120, 130, 145)
        draw.line((px0, cy - 5, true_x, cy - 5), fill=true_color, width=4)
        if identifiable:
            id_x = _log_map(K_id[j], x_lo, x_hi, px0, px1)
            draw.line((px0, cy + 4, id_x, cy + 4), fill=C_ORANGE, width=4)
            draw_text(draw, (id_x + 4, cy + 2), f"{K_id[j] / 1e3:.1f}k", 8, C_MUTED, anchor="lm")
        else:
            draw_text(draw, (min(true_x + 6, px1 - 4), cy + 2), "不可辨识", 8, C_DIM, anchor="lm")
    draw_text(draw, (px1 + 2, y0 + 28), "真值", 8, (88, 132, 190), anchor="lm")
    draw_text(draw, (px1 + 2, y0 + 42), "辨识", 8, C_ORANGE, anchor="lm")


def draw_workspace_scatter(draw, box, points, current_idx, title):
    x0, y0, x1, y1 = box
    chart_frame(draw, box, title, "x / m", "y / m")
    px0, py0, px1, py1 = x0 + 34, y0 + 30, x1 - 14, y1 - 28
    lo, hi = -1.0, 1.0
    for value in (-0.5, 0.0, 0.5):
        x = _lin_map(value, lo, hi, px0, px1)
        y = _lin_map(value, lo, hi, py1, py0)
        draw.line((x, py0, x, py1), fill=C_GRID, width=1)
        draw.line((px0, y, px1, y), fill=C_GRID, width=1)
    for i, p in enumerate(points):
        x = _lin_map(p[0], lo, hi, px0, px1)
        y = _lin_map(p[1], lo, hi, py1, py0)
        if i == current_idx:
            draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=C_WHITE)
        else:
            draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(70, 200, 220))
    draw_text(draw, (px0 + 4, py0 + 4), "○ 已测位形", 9, (70, 200, 220))
    draw_text(draw, (px0 + 74, py0 + 4), "● 当前", 9, C_WHITE)
    for value in (-1.0, 0.0, 1.0):
        x = _lin_map(value, lo, hi, px0, px1)
        y = _lin_map(value, lo, hi, py1, py0)
        draw_text(draw, (x, py1 + 4), f"{value:g}", 8, C_DIM, anchor="mt")
        draw_text(draw, (px0 - 4, y), f"{value:g}", 8, C_DIM, anchor="rm")


def panel_header(draw, x, y, title, subtitle):
    draw_text(draw, (x, y), title, 18, C_TEXT, bold=True)
    draw_text(draw, (x, y + 25), subtitle, 11, C_MUTED)


def stat_card(draw, box, label, value, accent=C_TEXT):
    panel(draw, box, C_PANEL, C_GRID)
    x0, y0, x1, y1 = box
    draw_text(draw, (x0 + 10, y0 + 8), label, 10, C_DIM)
    draw_text(draw, (x0 + 10, y1 - 10), value, 19, accent, bold=True, anchor="ls")


# ---------------------------------------------------------------------------
# Dynamic scene geoms
# ---------------------------------------------------------------------------
def scene_sphere(scene, pos, radius, rgba):
    if scene.ngeom >= scene.maxgeom:
        return
    geom = scene.geoms[scene.ngeom]
    mujoco.mjv_initGeom(
        geom,
        mujoco.mjtGeom.mjGEOM_SPHERE,
        np.array([radius, 0.0, 0.0]),
        np.asarray(pos, dtype=float),
        np.eye(3).flatten(),
        np.asarray(rgba, dtype=float),
    )
    scene.ngeom += 1


def _rotation_z_to(direction):
    direction = np.asarray(direction, dtype=float)
    length = np.linalg.norm(direction)
    if length < 1e-12:
        return np.eye(3)
    u = direction / length
    z = np.array([0.0, 0.0, 1.0])
    axis = np.cross(z, u)
    sine = np.linalg.norm(axis)
    if sine < 1e-9:
        return np.eye(3) if u[2] > 0 else Rotation.from_rotvec([np.pi, 0.0, 0.0]).as_matrix()
    axis /= sine
    angle = np.arccos(np.clip(np.dot(z, u), -1.0, 1.0))
    return Rotation.from_rotvec(axis * angle).as_matrix()


def scene_capsule(scene, p0, p1, radius, rgba):
    if scene.ngeom >= scene.maxgeom:
        return
    p0 = np.asarray(p0, dtype=float)
    p1 = np.asarray(p1, dtype=float)
    delta = p1 - p0
    length = np.linalg.norm(delta)
    if length < 1e-9:
        return
    geom = scene.geoms[scene.ngeom]
    mujoco.mjv_initGeom(
        geom,
        mujoco.mjtGeom.mjGEOM_CAPSULE,
        np.array([radius, length / 2.0, 0.0]),
        (p0 + p1) / 2.0,
        _rotation_z_to(delta).flatten(),
        np.asarray(rgba, dtype=float),
    )
    scene.ngeom += 1


def scene_arrow(scene, start, end, radius, rgba):
    # MuJoCo's Python enum exposes no cone primitive; a capsule plus a larger
    # end sphere reads clearly at the 2-5 mm scale used here.
    scene_capsule(scene, start, end, radius, rgba)
    scene_sphere(scene, end, radius * 2.6, rgba)


# ---------------------------------------------------------------------------
# Timeline
# ---------------------------------------------------------------------------
def build_timeline(data):
    true = data["true"]
    qs_cal = data["qs_cal"]
    campaigns = data["campaigns"]
    details = data["details"]
    target_tcp = np.asarray(data["details"][2.0]["nominal"]["target_tcp"])
    nominal_err = np.asarray(data["details"][2.0]["nominal"]["pos"])
    candidates = [
        i for i in range(len(data["qs_val"]))
        if target_tcp[i, 2] > 0.55 and -0.9 < target_tcp[i, 0] < 0.5
    ]
    if len(candidates) >= 8:
        chosen = sorted(candidates, key=lambda i: nominal_err[i], reverse=True)[:8]
    else:
        chosen = list(np.argsort(nominal_err)[-8:])
    val_indices = np.asarray(sorted(chosen), dtype=int)
    home = np.array([0.7, -0.9, -0.2, 0.3, 0.8, 0.2])
    q_home = deflected_q(true, home, K_TRUE, 0.0)
    q_id = deflected_q(true, np.array([0.4, -1.0, -0.5, 0.2, 0.6, 0.0]), K_TRUE, 0.0)
    frames = []

    for _ in range(45):
        frames.append({"phase": "intro", "q": q_home, "load": 0.0, "beam": None,
                       "measure_count": 0, "pose_idx": 0})

    q_prev = q_home
    for load in (0.0, LOAD_CAL_KG):
        if load > 0:
            for _ in range(30):
                frames.append({"phase": "load", "q": q_prev, "load": load, "beam": None,
                               "measure_count": N_CAL, "pose_idx": N_CAL - 1})
        true_qs = campaigns[load]["true_q"]
        for i, q_end in enumerate(true_qs):
            for f in range(6):
                a = smoothstep(f / 5.0)
                frames.append(
                    {
                        "phase": "cal",
                        "q": lerp_q(q_prev, q_end, a),
                        "load": load,
                        "beam": reflector_points(true, q_end)[i % 3] if f == 5 else None,
                        "measure_count": i + 1 if f == 5 else i,
                        "pose_idx": i,
                    }
                )
            q_prev = q_end

    for f in range(90):
        a = smoothstep(f / 25.0)
        frames.append({"phase": "identify", "q": lerp_q(q_prev, q_id, a), "load": 0.0,
                       "beam": None, "measure_count": N_CAL, "pose_idx": N_CAL - 1})
    q_prev = q_id

    for pose_idx in val_indices:
        for stage in ("nominal", "rigid", "compliant"):
            q_end = details[2.0][stage]["q_true"][pose_idx]
            target = details[2.0][stage]["target_tcp"][pose_idx]
            error_mm = details[2.0][stage]["pos"][pose_idx] * 1e3
            achieved = tcp_point(true, q_end)
            for f in range(6):
                a = smoothstep(f / 5.0)
                frames.append(
                    {
                        "phase": "validate",
                        "q": lerp_q(q_prev, q_end, a),
                        "load": 2.0,
                        "beam": None,
                        "measure_count": N_CAL,
                        "pose_idx": pose_idx,
                        "stage": stage,
                        "target": target,
                        "achieved": achieved,
                        "error_mm": error_mm,
                        "show_error": f >= 4,
                    }
                )
            q_prev = q_end

    for f in range(60):
        a = smoothstep(f / 30.0)
        frames.append({"phase": "outro", "q": lerp_q(q_prev, q_home, a), "load": 0.0,
                       "beam": None, "measure_count": N_CAL, "pose_idx": N_CAL - 1})
    return frames, val_indices


# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------
def panel_measure(draw, x0, y0, w, frame, data):
    panel_header(draw, x0, y0, "① 激光跟踪测量", "3 靶标刚性板 · 逐点测量 · 40 标定位形")
    count = frame["measure_count"]
    cards = [
        ("标定位形", f"{count} / {N_CAL}"),
        ("测量点", f"{count * 3}"),
        ("当前负载", f"{frame['load']:.0f} kg" if frame["load"] > 0 else "0 kg"),
        ("跟踪仪噪声", "≈ 28 µm"),
    ]
    for i, (label, value) in enumerate(cards):
        cx = x0 + (i % 2) * (w / 2 + 4)
        cy = y0 + 42 + (i // 2) * 66
        stat_card(draw, (cx, cy, cx + w / 2 - 4, cy + 56), label, value,
                  C_AQUA if i == 0 else C_TEXT)
    draw_workspace_scatter(
        draw,
        (x0, y0 + 190, x0 + w, y0 + 430),
        data["tcp_by_load"][frame["load"]],
        frame["pose_idx"] if count > 0 else -1,
        "TCP 测量覆盖（俯视 x-y）",
    )
    draw_text(draw, (x0 + 4, y0 + 500),
              "每点独立加噪：15 µm + 6 µm/m；1% 粗大误差用 Huber 抑制",
              10, C_DIM)
    draw_text(draw, (x0 + 4, y0 + 520),
              "两轮测量使用完全相同的 40 个位形，仅负载不同",
              10, C_DIM)


def panel_identify(draw, x0, y0, w, data):
    panel_header(draw, x0, y0, "② 误差辨识", "负载差分先分离柔顺，再做几何标定")
    draw_singular_bars(
        draw,
        (x0, y0 + 42, x0 + w, y0 + 258),
        data["S_final"],
        data["rank_final"],
        "标定雅可比奇异值谱（缩放参数）",
    )
    draw_stiffness_bars(
        draw,
        (x0, y0 + 274, x0 + w, y0 + 486),
        K_TRUE,
        data["stiffness"],
        "关节刚度（N·m/rad）：真值 vs 辨识",
    )
    draw_text(draw, (x0 + 4, y0 + 510),
              f"LM 评估 {data['compliant_fit']['nfev']} 次 · 训练残差 "
              f"{data['compliant_fit']['residual_rms_mm']:.3f} mm",
              10, C_DIM)
    draw_text(draw, (x0 + 4, y0 + 530),
              "K1 绕竖直轴、K6 绕工具轴：重力力矩为零，本实验不可辨识",
              10, C_DIM)


def panel_validate(draw, x0, y0, w, frame, data):
    stage = frame["stage"]
    panel_header(draw, x0, y0, "③ 独立验证 · 2 kg 未标定负载",
                 "20 个未参与标定的位形 · 同一目标位姿")
    color = STAGE_COLORS[stage]
    panel(draw, (x0, y0 + 42, x0 + w, y0 + 136), C_PANEL, C_GRID)
    draw_text(draw, (x0 + 14, y0 + 54), STAGE_CN[stage], 12, C_MUTED)
    draw_text(draw, (x0 + 14, y0 + 120), f"{frame['error_mm']:.3f} mm", 30, color, bold=True)
    draw_text(draw, (x0 + w - 14, y0 + 56), "当前位置误差", 10, C_DIM, anchor="ra")
    draw_text(draw, (x0 + w - 14, y0 + 76), "左侧误差矢量 ×30 放大", 9, C_DIM, anchor="ra")

    draw_text(draw, (x0 + 4, y0 + 164), "2 kg 负载 · 位置误差 RMS / 最大", 12, C_TEXT, bold=True)
    top = max(data["results"][2.0][name]["position_rms_mm"] for name in STAGE_COLORS)
    for i, name in enumerate(("nominal", "rigid", "compliant")):
        ry = y0 + 192 + i * 58
        active = name == stage
        if active:
            draw.rounded_rectangle((x0 - 2, ry - 7, x0 + w + 2, ry + 43), radius=6,
                                   fill=(24, 36, 50), outline=STAGE_COLORS[name], width=1)
        draw_text(draw, (x0 + 4, ry + 2), STAGE_CN[name], 11,
                  C_TEXT if active else C_MUTED)
        bar_x0 = x0 + 4
        bar_y = ry + 20
        bar_w = int((w - 12) * min(1.0, data["results"][2.0][name]["position_rms_mm"] / top))
        draw.rounded_rectangle((bar_x0, bar_y, bar_x0 + max(4, bar_w), bar_y + 12), radius=4,
                               fill=STAGE_COLORS[name])
        rms = data["results"][2.0][name]["position_rms_mm"]
        pmax = data["results"][2.0][name]["position_max_mm"]
        draw_text(draw, (x0 + w - 4, ry + 2), f"RMS {rms:.3f} mm · max {pmax:.2f} mm", 9,
                  C_TEXT if active else C_MUTED, anchor="ra")

    draw_text(draw, (x0 + 4, y0 + 392), "同一批 80 组测量数据、同一优化器", 10, C_DIM)
    draw_text(draw, (x0 + 4, y0 + 412), "唯一差异：是否启用力矩相关柔顺项", 10, C_DIM)
    draw_text(draw, (x0 + 4, y0 + 450), "验证目标由真值模型生成的可行位姿给出", 10, C_DIM)
    draw_text(draw, (x0 + 4, y0 + 470), "不包含视觉/目标检测误差", 10, C_DIM)
    draw_text(draw, (x0 + 4, y0 + 508), "误差矢量 = 目标 TCP − 实际 TCP", 10, C_DIM)


def panel_summary(draw, x0, y0, w, data, intro=False):
    panel_header(draw, x0, y0, "MuJoCo 绝对精度标定",
                 "6 轴臂 · 三靶标激光跟踪 · 双负载柔顺辨识")
    values = [
        ("未标定名义模型", f"{data['results'][0.0]['nominal']['position_rms_mm']:.2f} mm", C_BLUE),
        ("刚性几何标定", f"{data['results'][0.0]['rigid']['position_rms_mm']:.2f} mm", C_ORANGE),
        ("几何 + 柔顺补偿", f"{data['results'][0.0]['compliant']['position_rms_mm']:.3f} mm", C_AQUA),
    ]
    for i, (label, value, color) in enumerate(values):
        cy = y0 + 70 + i * 92
        panel(draw, (x0, cy, x0 + w, cy + 76), C_PANEL, C_GRID)
        draw_text(draw, (x0 + 14, cy + 14), label, 11, C_MUTED)
        draw_text(draw, (x0 + 14, cy + 62), value, 26, color, bold=True)
    draw_text(draw, (x0 + 4, y0 + 370), "独立验证位置 RMS（0 kg）", 11, C_DIM)
    draw_text(draw, (x0 + 4, y0 + 400),
              "22 / 24 个 MDH 方向可辨识；2 个零空间方向", 11, C_TEXT)
    draw_text(draw, (x0 + 4, y0 + 422),
              "来自 2/3 轴平行的 d 参数规范自由度", 11, C_TEXT)
    draw_text(draw, (x0 + 4, y0 + 460),
              "4 kg 负载参与辨识；2 kg 负载为未标定检验", 11, C_MUTED)
    draw_text(draw, (x0 + 4, y0 + 500),
              "仿真实验，非实机数据", 10, C_DIM)


# ---------------------------------------------------------------------------
# Frame composition
# ---------------------------------------------------------------------------
PHASE_CAPTION = {
    "intro": "MuJoCo 6 轴工作单元 · 三靶标激光跟踪测量 · 40 个标定位形 + 20 个独立验证位形",
    "cal": "机器人静止后逐点测量三个靶标；无负载与 4 kg 负载重复同一组位形",
    "load": "挂载 4 kg 负载，重复同一 40 个位形：两次测量的差值只包含关节柔顺",
    "identify": "24 个 MDH 参数中 22 个方向可辨识；负载差分离出 K2–K5 四个关节刚度",
    "validate": "同一目标位姿、三种模型：名义 → 刚性几何 → 几何 + 柔顺；2 kg 负载未参与标定",
    "outro": "结果来自公开脚本与固定种子；视频为节选验证位形，完整 20 个位形见数据表",
}


def compose_frame(render_img, frame, frame_idx, total, data):
    canvas = Image.new("RGB", (W, H), C_BG)
    canvas.paste(Image.fromarray(render_img), (14, 76))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((12, 74, 14 + PNL_W, 76 + PNL_H), radius=6, outline=(30, 42, 58), width=1)

    nominal_mm = data["results"][0.0]["nominal"]["position_rms_mm"]
    compliant_mm = data["results"][0.0]["compliant"]["position_rms_mm"]
    draw_text(
        draw,
        (20, 10),
        f"机械臂绝对精度标定：{nominal_mm:.2f} mm → {compliant_mm:.3f} mm",
        25,
        C_TEXT,
        bold=True,
    )
    draw_text(draw, (21, 46),
              "MuJoCo 6 轴 · 三靶标激光跟踪 · 负载差分柔顺辨识 · 独立位形验证",
              13, C_MUTED)
    draw_text(draw, (W - 20, 16), f"{frame_idx + 1:03d} / {total:03d}   ·   {frame_idx / FPS:04.1f} s",
              13, C_MUTED, anchor="ra")

    panel(draw, (786, 76, W - 14, 646), C_PANEL, C_GRID)
    x0, y0, w = 798, 88, W - 14 - 12 - 798
    if frame["phase"] in ("intro", "outro"):
        panel_summary(draw, x0, y0, w, data)
    elif frame["phase"] == "cal":
        panel_measure(draw, x0, y0, w, frame, data)
    elif frame["phase"] == "load":
        panel_measure(draw, x0, y0, w, frame, data)
    elif frame["phase"] == "identify":
        panel_identify(draw, x0, y0, w, data)
    else:
        panel_validate(draw, x0, y0, w, frame, data)

    draw_text(draw, (20, 660), PHASE_CAPTION[frame["phase"]], 13, C_TEXT)
    draw_text(draw, (20, 694),
              "仿真实验 · 固定种子 · 数据与脚本：scripts/generate_calibration_showcase.py",
              11, C_DIM)
    return canvas


# ---------------------------------------------------------------------------
# Poster
# ---------------------------------------------------------------------------
def draw_error_inset(draw, x0, y0, errors, color):
    w, h = 162, 150
    panel(draw, (x0, y0, x0 + w, y0 + h), (8, 13, 20), C_GRID)
    draw_text(draw, (x0 + 8, y0 + 6), "20 位形误差矢量", 9, C_MUTED, bold=True)
    draw_text(draw, (x0 + 8, y0 + 20), "x-y 投影 · 1 mm 刻度", 8, C_DIM)
    cx, cy = x0 + w / 2.0, y0 + h - 38.0
    scale = 8.0  # px per mm
    draw.line((cx - 52, cy, cx + 52, cy), fill=C_GRID, width=1)
    draw.line((cx, cy - 42, cx, cy + 20), fill=C_GRID, width=1)
    draw.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), outline=C_GRID, width=1)
    for error in errors:
        ex = float(error[0]) * 1e3 * scale
        ey = -float(error[1]) * 1e3 * scale
        end = (cx + ex, cy + ey)
        draw.line((cx, cy, *end), fill=color, width=1)
        draw.ellipse((end[0] - 1.5, end[1] - 1.5, end[0] + 1.5, end[1] + 1.5), fill=color)
    draw.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=C_WHITE)
    # 1 mm scale bar
    sx0 = x0 + 10
    sy = y0 + h - 10
    draw.line((sx0, sy, sx0 + scale, sy), fill=C_TEXT, width=2)
    draw_text(draw, (sx0 + scale + 4, sy - 5), "1 mm", 8, C_MUTED)


def render_poster(data, image_dir: Path):
    true = data["true"]
    robot = MujocoRobot(true)
    renderer = mujoco.Renderer(robot.model, height=450, width=600)
    camera = mujoco.MjvCamera()
    camera.azimuth = 75.0
    camera.elevation = -10.0
    camera.distance = 1.8

    targets = np.asarray(data["details"][0.0]["nominal"]["target_tcp"])
    nominal_err = np.asarray(data["details"][0.0]["nominal"]["pos"])
    # Prefer a pose whose error vector lies mostly in the horizontal plane so the
    # close-up camera (elevation -10 deg) shows the vector rather than foreshortening it.
    best_score = -1.0
    pose_idx = int(np.argmax(nominal_err))
    for i in range(len(targets)):
        if not (targets[i, 2] > 0.55 and -0.9 < targets[i, 0] < 0.5):
            continue
        achieved = np.asarray(data["details"][0.0]["nominal"]["q_true"][i])
        achieved = tcp_point(true, achieved)
        error = achieved - targets[i]
        horizontal = float(np.hypot(error[0], error[1]))
        score = horizontal * float(np.linalg.norm(error))
        if score > best_score:
            best_score = score
            pose_idx = i

    images = {}
    for stage in ("nominal", "compliant"):
        q_true = data["details"][0.0][stage]["q_true"][pose_idx]
        target = data["details"][0.0][stage]["target_tcp"][pose_idx]
        achieved = tcp_point(true, q_true)
        robot.set_payload_visible(False)
        robot.set_q(q_true)
        camera.lookat[:] = target
        renderer.update_scene(robot.data, camera=camera)
        color = STAGE_COLORS[stage]
        scene_sphere(renderer.scene, target, 0.012, (245, 249, 253, 245))
        scene_sphere(renderer.scene, achieved, 0.014, (*color, 255))
        if stage == "nominal":
            scene_arrow(renderer.scene, target, target + 30.0 * (achieved - target),
                        0.0042, (*color, 255))
        images[stage] = renderer.render()
    renderer.close()

    canvas = Image.new("RGB", (W, H), C_BG)
    draw = ImageDraw.Draw(canvas)
    draw_text(draw, (24, 15), "机械臂绝对精度标定", 28, C_TEXT, bold=True)
    draw_text(draw, (25, 53), "MuJoCo 6 轴 · 三靶标激光跟踪 · 负载差分关节柔顺辨识", 13, C_MUTED)
    draw_text(draw, (W - 24, 20), "SIMULATION · 2026.11", 11, C_DIM, anchor="ra")

    for stage, x in (("nominal", 24), ("compliant", 656)):
        canvas.paste(Image.fromarray(images[stage]), (x, 90))
        draw.rounded_rectangle((x, 90, x + 600, 540), radius=6, outline=C_GRID, width=1)
        errors = [
            tcp_point(true, q) - target
            for q, target in zip(
                data["details"][0.0][stage]["q_true"],
                data["details"][0.0][stage]["target_tcp"],
            )
        ]
        draw_error_inset(draw, x + 426, y0=370, errors=errors, color=STAGE_COLORS[stage])
        err_mm = data["details"][0.0][stage]["pos"][pose_idx] * 1e3
        label = "标定前 · 名义模型" if stage == "nominal" else "标定后 · 几何 + 柔顺"
        draw_text(draw, (x, 552), label, 13, C_MUTED)
        color = STAGE_COLORS[stage]
        note = "误差矢量 ×30 放大" if stage == "nominal" else "误差已小于像素尺度"
        draw_text(draw, (x, 576), note, 10, C_DIM)
        draw_text(draw, (x, 614), f"{err_mm:.3f} mm", 30, color, bold=True)

    rms = {stage: data["results"][0.0][stage]["position_rms_mm"] for stage in STAGE_COLORS}
    draw_text(draw, (24, 662),
              f"0 kg 独立验证 · 20 个位形 · 位置 RMS：名义 {rms['nominal']:.3f} mm → "
              f"刚性几何 {rms['rigid']:.3f} mm → 几何 + 柔顺 {rms['compliant']:.3f} mm",
              12, C_TEXT)
    draw_text(draw, (24, 694),
              "仿真实验，非实机数据 · 数据与脚本见项目页 · scripts/generate_calibration_showcase.py",
              10, C_DIM)
    canvas.save(image_dir / "poster.webp", quality=92)
    print("poster written:", image_dir / "poster.webp", flush=True)


# ---------------------------------------------------------------------------
# Video
# ---------------------------------------------------------------------------
def render_video(
    data,
    image_dir: Path,
    video_dir: Path,
    skip_video: bool,
    max_frames: int = 0,
    preview_frame: int = -1,
):
    true = data["true"]
    robot = MujocoRobot(true)
    timeline, val_indices = build_timeline(data)
    renderer = mujoco.Renderer(robot.model, height=PNL_H, width=PNL_W)
    camera = mujoco.MjvCamera()
    camera.lookat[:] = [-0.20, 0.0, 0.62]
    camera.distance = 2.4
    camera.azimuth = 75.0
    camera.elevation = -10.0

    if preview_frame >= 0:
        idx = int(np.clip(preview_frame, 0, len(timeline) - 1))
        frame = timeline[idx]
        robot.set_payload_visible(frame["load"] > 0 and frame["phase"] in ("cal", "load"))
        robot.set_q(frame["q"])
        if frame["phase"] == "validate":
            camera.lookat[:] = frame["target"]
            camera.distance = 2.0
        renderer.update_scene(robot.data, camera=camera)
        if frame["beam"] is not None:
            scene_capsule(renderer.scene, robot.site_pos("tracker_head"), frame["beam"],
                          0.0018, (255, 74, 58, 255))
        if frame["phase"] == "validate":
            target, achieved = frame["target"], frame["achieved"]
            scene_sphere(renderer.scene, target, 0.024, (245, 249, 253, 235))
            scene_sphere(renderer.scene, achieved, 0.026, (*STAGE_COLORS[frame["stage"]], 255))
            scene_arrow(renderer.scene, target, target + 30.0 * (achieved - target),
                        0.0055, (*STAGE_COLORS[frame["stage"]], 255))
        canvas = compose_frame(renderer.render(), frame, idx, len(timeline), data)
        canvas.save(image_dir / "preview.webp", quality=92)
        renderer.close()
        print("preview written:", image_dir / "preview.webp", flush=True)
        return

    if skip_video:
        return

    video_path = video_dir / "demo.mp4"
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(video_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = len(timeline) if max_frames <= 0 else min(len(timeline), max_frames)
    try:
        for idx in range(total):
            frame = timeline[idx]
            robot.set_payload_visible(frame["load"] > 0 and frame["phase"] in ("cal", "load"))
            robot.set_q(frame["q"])
            if frame["phase"] == "validate":
                camera.lookat[:] = frame["target"]
                camera.distance = 2.0
            else:
                camera.lookat[:] = [-0.20, 0.0, 0.62]
                camera.distance = 2.4
            renderer.update_scene(robot.data, camera=camera)

            if frame["phase"] == "cal" and frame["measure_count"] > 0:
                color = (70, 200, 220, 190) if frame["load"] == 0.0 else (231, 102, 36, 190)
                for i in range(min(frame["measure_count"], N_CAL)):
                    for point in data["campaigns"][frame["load"]]["measured"][i]:
                        scene_sphere(renderer.scene, point, 0.0042, color)
            if frame["beam"] is not None:
                head = robot.site_pos("tracker_head")
                scene_capsule(renderer.scene, head, frame["beam"], 0.0018, (255, 74, 58, 255))
                scene_sphere(renderer.scene, frame["beam"], 0.010, (255, 190, 120, 230))
            if frame["phase"] == "validate":
                target = frame["target"]
                achieved = frame["achieved"]
                scene_sphere(renderer.scene, target, 0.024, (245, 249, 253, 235))
                if frame.get("show_error"):
                    color = STAGE_COLORS[frame["stage"]]
                    scene_sphere(renderer.scene, achieved, 0.026, (*color, 255))
                    shown = target + 30.0 * (achieved - target)
                    scene_arrow(renderer.scene, target, shown, 0.0055, (*color, 255))
                else:
                    scene_sphere(renderer.scene, target, 0.014, (245, 249, 253, 120))

            render_img = renderer.render()
            canvas = compose_frame(render_img, frame, idx, total, data)
            proc.stdin.write(canvas.tobytes())
            if (idx + 1) % 120 == 0:
                print(f"  rendered {idx + 1}/{total} frames", flush=True)
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg encoding failed")
    except BaseException:
        if proc.poll() is None:
            proc.terminate()
        raise
    finally:
        renderer.close()
    print("video written:", video_path, flush=True)


# ---------------------------------------------------------------------------
# Static figures
# ---------------------------------------------------------------------------
def render_figures(data, image_dir: Path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.family": "Noto Sans CJK JP",
            "axes.unicode_minus": False,
            "figure.facecolor": "#ffffff",
            "axes.facecolor": "#ffffff",
            "axes.edgecolor": "#d7dce3",
            "axes.labelcolor": "#33383f",
            "xtick.color": "#5b626b",
            "ytick.color": "#5b626b",
            "grid.color": "#e6e9ed",
            "grid.linewidth": 0.8,
            "axes.grid": True,
            "axes.axisbelow": True,
        }
    )
    stage_order = ("nominal", "rigid", "compliant")
    colors = {"nominal": "#257de0", "rigid": "#f47230", "compliant": "#00b894"}
    labels = {"nominal": "名义模型", "rigid": "刚性几何标定", "compliant": "几何 + 柔顺补偿"}

    # Figure 1: validation CDF (2 kg) + RMS by payload.
    fig, (ax0, ax1) = plt.subplots(
        1, 2, figsize=(9.2, 4.2), gridspec_kw={"width_ratios": [1.35, 1.0]}
    )
    for stage in stage_order:
        err = np.sort(np.asarray(data["details"][2.0][stage]["pos"]) * 1e3)
        ys = np.arange(1, len(err) + 1) / len(err) * 100.0
        ax0.step(err, ys, where="post", color=colors[stage], lw=2.0, label=labels[stage])
        q90 = float(np.percentile(err, 90))
        ax0.plot([q90], [90], "o", color=colors[stage], ms=5)
        ax0.annotate(
            labels[stage],
            xy=(q90, 90),
            xytext=(7, -14),
            textcoords="offset points",
            fontsize=8,
            color="#33383f",
        )
    ax0.set_xscale("log")
    ax0.set_xlim(0.04, 10)
    ax0.set_ylim(0, 101)
    ax0.set_xlabel("位置误差 / mm")
    ax0.set_ylabel("累计占比 / %")
    ax0.set_title("独立验证 · 2 kg 未标定负载", fontsize=10, loc="left")
    ax0.axvline(0.1, color="#9aa3ae", lw=1, ls=(0, (4, 4)))
    ax0.text(0.105, 4, "0.1 mm", fontsize=8, color="#5b626b")
    ax0.legend(frameon=False, loc="lower right", fontsize=8)

    x = np.arange(len(LOAD_VAL_KG))
    width = 0.24
    for i, stage in enumerate(stage_order):
        vals = [data["results"][load][stage]["position_rms_mm"] for load in LOAD_VAL_KG]
        bars = ax1.bar(x + (i - 1) * width, vals, width * 0.92, color=colors[stage],
                       label=labels[stage], linewidth=0)
        for bar, val in zip(bars, vals):
            ax1.text(bar.get_x() + bar.get_width() / 2, val + 0.04,
                     f"{val:.2f}" if val >= 0.1 else f"{val:.3f}",
                     ha="center", va="bottom", fontsize=7, color="#33383f")
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"{int(load)} kg" for load in LOAD_VAL_KG])
    ax1.set_ylabel("位置 RMS / mm")
    ax1.set_title("各负载下的位置 RMS", fontsize=10, loc="left")
    ax1.set_ylim(0, 2.55)
    ax1.legend(frameon=False, fontsize=8, loc="upper right")
    fig.tight_layout()
    fig.savefig(image_dir / "validation-error.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    # Figure 2: singular values + stiffness identification.
    fig, (ax0, ax1) = plt.subplots(
        1, 2, figsize=(9.2, 4.0), gridspec_kw={"width_ratios": [1.2, 1.0]}
    )
    S = np.asarray(data["S_final"], dtype=float)
    rank = int(data["rank_final"])
    idx = np.arange(1, len(S) + 1)
    shown = np.maximum(S, 1e-7)
    ax0.bar(idx[:rank], shown[:rank], color="#257de0", width=0.8, linewidth=0)
    ax0.bar(idx[rank:], shown[rank:], color="#b8c0cb", width=0.8, linewidth=0)
    ax0.set_yscale("log")
    ax0.set_ylim(1e-7, 1e-1)
    ax0.set_xlabel("方向序号")
    ax0.set_ylabel("奇异值（缩放参数）")
    ax0.set_title(f"标定雅可比：{rank}/24 可辨识方向", fontsize=10, loc="left")
    ax0.text(0.98, 0.94, f"cond = {data['S_final'][0] / data['S_final'][rank - 1]:.0f}",
             transform=ax0.transAxes, ha="right", va="top", fontsize=8, color="#5b626b")
    ax0.text(0.98, 0.84, "灰色：2 个零空间方向", transform=ax0.transAxes,
             ha="right", va="top", fontsize=8, color="#5b626b")

    joints = np.arange(2, 6)
    K_t = np.asarray(K_TRUE[joints - 1], dtype=float)
    K_e = np.asarray([data["stiffness"][j - 1] for j in joints], dtype=float)
    yy = np.arange(len(joints))
    ax1.barh(yy - 0.18, K_t, height=0.32, color="#257de0", linewidth=0, label="真值")
    ax1.barh(yy + 0.18, K_e, height=0.32, color="#f47230", linewidth=0, label="辨识值")
    for y, kt, ke in zip(yy, K_t, K_e):
        ax1.text(kt * 1.06, y - 0.18, f"{kt / 1e3:.0f}k", va="center", fontsize=7, color="#33383f")
        ax1.text(ke * 1.06, y + 0.18, f"{ke / 1e3:.0f}k", va="center", fontsize=7, color="#33383f")
    ax1.set_xscale("log")
    ax1.set_xlim(1e3, 1.5e5)
    ax1.set_yticks(yy)
    ax1.set_yticklabels([f"J{j}" for j in joints])
    ax1.set_xlabel("关节刚度 / N·m/rad")
    ax1.set_title("双负载差分：关节刚度辨识", fontsize=10, loc="left")
    ax1.legend(frameon=False, fontsize=8, loc="upper right", bbox_to_anchor=(1.0, 1.14), ncol=2)
    ax1.text(1.0, -0.20, "J1 / J6：重力力矩为零，不可辨识",
             transform=ax1.transAxes, ha="right", fontsize=7.5, color="#5b626b")
    fig.tight_layout()
    fig.savefig(image_dir / "identifiability-compliance.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    for name in ("validation-error", "identifiability-compliance"):
        png = image_dir / f"{name}.png"
        Image.open(png).convert("RGB").save(image_dir / f"{name}.webp", quality=92)
        png.unlink()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    site = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulate-only", action="store_true", help="Write metrics/CSV without media")
    parser.add_argument("--skip-video", action="store_true", help="Generate figures but not the MP4")
    parser.add_argument("--max-frames", type=int, default=0, help="Debug: render only N video frames")
    parser.add_argument("--preview-frame", type=int, default=-1, help="Debug: render one timeline frame to preview.webp")
    parser.add_argument("--output-root", type=Path, default=site / "public")
    args = parser.parse_args()

    out = args.output_root.resolve()
    data_dir = out / "assets/data" / SLUG
    image_dir = out / "assets/img/projects" / SLUG
    video_dir = out / "assets/videos" / SLUG
    for directory in (data_dir, image_dir, video_dir):
        directory.mkdir(parents=True, exist_ok=True)

    true = true_params()
    robot = MujocoRobot(true)

    # Cross-check the MuJoCo model against the analytic FK.
    rng_check = np.random.default_rng(7)
    fk_mismatch = 0.0
    for _ in range(12):
        q = rng_check.uniform(QMIN, QMAX)
        fk_mismatch = max(
            fk_mismatch,
            float(np.max(np.abs(robot.reflector_points(q) - reflector_points(true, q)))),
        )
    print(f"MuJoCo/Python FK max mismatch: {fk_mismatch * 1e6:.3f} um", flush=True)

    rng_poses = np.random.default_rng(SEED_POSES)
    qs_cal, selection_info = select_poses(NOMINAL, rng_poses)
    qs_val = select_validation_poses(NOMINAL, qs_cal, np.random.default_rng(SEED_VAL))

    campaigns = measure_campaigns(
        robot,
        true,
        qs_cal,
        (0.0, LOAD_CAL_KG),
        (SEED_MEAS, SEED_MEAS + 1),
    )
    meas0 = campaigns[0.0]["measured"]
    meas4 = campaigns[LOAD_CAL_KG]["measured"]
    outlier_count = int(
        sum(
            flag
            for load in (0.0, LOAD_CAL_KG)
            for pose_flags in campaigns[load]["outliers"]
            for flag in pose_flags
        )
    )

    stiffness, compliance_info = fit_compliance(NOMINAL, qs_cal, meas0, meas4)
    stiffness_fit = np.where(np.isfinite(stiffness), stiffness, K_RIGID)

    rigid_params, rigid_fit = fit_geometry(
        qs_cal,
        {0.0: meas0, LOAD_CAL_KG: meas4},
        (0.0, LOAD_CAL_KG),
        use_compliance=False,
        stiffness=None,
    )
    compliant_params, compliant_fit = fit_geometry(
        qs_cal,
        {0.0: meas0, LOAD_CAL_KG: meas4},
        (0.0, LOAD_CAL_KG),
        use_compliance=True,
        stiffness=stiffness_fit,
    )

    # Final identifiability report for the fitted compliance-aware model.
    qs_both = np.concatenate([qs_cal, qs_cal])
    load_both = np.concatenate([np.zeros(N_CAL), np.full(N_CAL, LOAD_CAL_KG)])
    J_final = np.zeros((0, 24))
    # Build the Jacobian in chunks so memory stays small.
    for start in range(0, len(qs_both), 10):
        chunk_q = qs_both[start : start + 10]
        chunk_l = load_both[start : start + 10]
        base = np.concatenate(
            [
                reflector_points(
                    compliant_params,
                    q + gravity_torque(compliant_params, q, load) / stiffness_fit,
                ).reshape(-1)
                for q, load in zip(chunk_q, chunk_l)
            ]
        )
        J = np.zeros((len(base), 24))
        for j in range(6):
            for k, step in enumerate([1e-6, 1e-6, 1e-6, 1e-6]):
                pert = [x.copy() for x in compliant_params]
                pert[k][j] += step
                points = np.concatenate(
                    [
                        reflector_points(
                            tuple(pert),
                            q + gravity_torque(tuple(pert), q, load) / stiffness_fit,
                        ).reshape(-1)
                        for q, load in zip(chunk_q, chunk_l)
                    ]
                )
                J[:, 4 * j + k] = (points - base) / step
        J_final = np.vstack([J_final, J * PARAM_SCALES[None, :]])
    S_final = np.linalg.svd(J_final, compute_uv=False)
    rank_final = int(np.sum(S_final > 1e-6 * S_final[0]))

    results, details = evaluate(
        true,
        qs_val,
        {
            "nominal": NOMINAL,
            "rigid": rigid_params,
            "compliant": compliant_params,
        },
        stiffness_fit,
    )
    methods = aggregate_methods(results)
    tcp_by_load = {
        load: [tcp_point(true, q_true) for q_true in campaigns[load]["true_q"]]
        for load in (0.0, LOAD_CAL_KG)
    }
    media_data = {
        "true": true,
        "qs_cal": qs_cal,
        "qs_val": qs_val,
        "campaigns": campaigns,
        "results": results,
        "details": details,
        "S_final": S_final,
        "rank_final": rank_final,
        "stiffness": stiffness,
        "stiffness_fit": stiffness_fit,
        "rigid_fit": rigid_fit,
        "compliant_fit": compliant_fit,
        "rigid_params": rigid_params,
        "compliant_params": compliant_params,
        "tcp_by_load": tcp_by_load,
    }

    # Exact same measurement sets for both fits -> strict ablation.
    print("identifiability:", rank_final, "rank, cond", S_final[0] / S_final[rank_final - 1])
    print("stiffness:", stiffness)
    print("rigid fit:", rigid_fit)
    print("compliant fit:", compliant_fit)
    print("methods:", json.dumps(methods, ensure_ascii=False), flush=True)

    metadata = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "experiment": (
            "MuJoCo 6-DOF absolute-accuracy calibration: 40 laser-tracker poses x 2 loads, "
            "load-differential joint compliance identification, compliance-aware geometric "
            "calibration, 20 independent validation poses x 3 payloads"
        ),
        "ablation_invariant": (
            "The rigid and compliance-aware geometric fits use the same 80 measurement sets "
            "(40 poses x 0 kg and 40 poses x 4 kg), same Huber loss, same pose set, and the "
            "same optimizer; the only difference is the torque-dependent joint-compliance term."
        ),
        "execution": "kinematic calibration simulation on a MuJoCo 6R workcell",
        "seed": {"poses": SEED_POSES, "measurement": SEED_MEAS, "validation": SEED_VAL, "eta": SEED_ETA},
        "model": {
            "description": "UR5e-like 6R, modified DH, 3 retro-reflectors on a rigid tool plate",
            "nominal": {
                "a_m": NOMINAL[0].tolist(),
                "alpha_rad": NOMINAL[1].tolist(),
                "d_m": NOMINAL[2].tolist(),
                "theta_offset_rad": NOMINAL[3].tolist(),
            },
            "true_deltas": {
                "da_mm": TRUE_DA_MM.tolist(),
                "dd_mm": TRUE_DD_MM.tolist(),
                "dalpha_deg": TRUE_DALPHA_DEG.tolist(),
                "dtheta_deg": TRUE_DTHETA_DEG.tolist(),
            },
            "tool_offset_m": TOOL_OFFSET_M,
            "reflector_radius_m": REFLECTOR_RADIUS_M,
            "payload_com_m": PAYLOAD_COM.tolist(),
            "payload_mass_kg": LOAD_CAL_KG,
            "link_masses_kg": LINK_MASSES.tolist(),
            "tool_mass_kg": TOOL_MASS,
        },
        "measurement": {
            "reflectors_per_pose": 3,
            "calibration_poses": N_CAL,
            "validation_poses": N_VAL,
            "calibration_loads_kg": [0.0, LOAD_CAL_KG],
            "validation_loads_kg": list(LOAD_VAL_KG),
            "tracker_sigma_base_um": TRACKER_SIGMA_BASE_M * 1e6,
            "tracker_sigma_per_m_um": TRACKER_SIGMA_PER_M * 1e6,
            "outlier_fraction": OUTLIER_FRACTION,
            "outlier_magnitude_mm": OUTLIER_MAGNITUDE_M * 1e3,
            "outlier_points": outlier_count,
            "per_visit_repeatability_deg": ETA_SIGMA_DEG,
            "base_frame": "tracker frame assumed registered to robot base (not identified)",
            "tool_plate": "rigid plate geometry assumed calibrated (not identified)",
        },
        "pose_selection": selection_info,
        "identifiability": {
            "n_parameters": 24,
            "rank": rank_final,
            "condition_number_retained": float(S_final[0] / S_final[rank_final - 1]),
            "singular_values_scaled": [float(v) for v in S_final],
            "null_space_note": (
                "Two null directions are the parallel shoulder/elbow axial-offset gauge; "
                "they do not affect TCP prediction. The weakest retained directions involve "
                "wrist twist parameters and have large parameter uncertainty but bounded "
                "prediction error."
            ),
        },
        "compliance": {
            "K_true_Nm_per_rad": K_TRUE.tolist(),
            "K_identified_Nm_per_rad": [
                None if not np.isfinite(v) else float(v) for v in stiffness
            ],
            "identifiable_joints": compliance_info["identifiable_joints"],
            "identification": compliance_info,
            "note": (
                "Joint 1 is vertical and joint 6 lies on the tool axis; gravity produces no "
                "moment about either, so they are not identifiable from this load test and "
                "are treated as rigid. Joint 6's residual compliance is part of the ~0.1 mm floor."
            ),
        },
        "fits": {
            "rigid": rigid_fit,
            "compliant": compliant_fit,
            "rigid_parameters": pack(rigid_params).tolist(),
            "compliant_parameters": pack(compliant_params).tolist(),
            "parameter_gauge_note": (
                "Individual MDH estimates are one representative solution. The two "
                "parallel-axis d directions are a gauge freedom and do not affect TCP "
                "prediction; evaluate calibration by held-out pose residuals, not by "
                "individual parameter recovery."
            ),
        },
        "methods": methods,
        "versions": {
            "python": platform.python_version(),
            "mujoco": mujoco.__version__,
            "numpy": np.__version__,
            "scipy": __import__("scipy").__version__,
        },
        "cross_checks": {
            "mujoco_python_fk_max_mismatch_um": fk_mismatch * 1e6,
        },
        "generator": {
            "file": "scripts/generate_calibration_showcase.py",
            "sha256": sha256(Path(__file__)),
        },
    }

    (data_dir / "metrics.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    write_calibration_csv(
        data_dir / "calibration-poses.csv",
        qs_cal,
        campaigns,
        {"rigid": rigid_params, "compliant": compliant_params},
        stiffness_fit,
    )
    write_validation_csv(data_dir / "validation.csv", qs_val, details)
    write_parameters(data_dir / "parameters.csv", true, rigid_params, compliant_params, stiffness)
    write_compliance(data_dir / "compliance.csv", stiffness)
    write_singular_csv(data_dir / "singular-values.csv", S_final)

    (data_dir / "README.md").write_text(
        "# Absolute-Accuracy Calibration Showcase\n\n"
        "Generated by `scripts/generate_calibration_showcase.py`.\n\n"
        f"- **Robot**: MuJoCo 6R arm built from true modified-DH parameters; nominal model differs by "
        f"link errors up to {np.max(np.abs(TRUE_DA_MM)):.2f} mm and joint offsets up to "
        f"{np.max(np.abs(TRUE_DTHETA_DEG)):.2f} deg.\n"
        f"- **Measurement**: {N_CAL} calibration poses x 2 loads (0 kg, {LOAD_CAL_KG:.1f} kg), "
        f"three reflectors per pose, laser-tracker noise "
        f"{TRACKER_SIGMA_BASE_M * 1e6:.0f} um + {TRACKER_SIGMA_PER_M * 1e6:.0f} um/m, "
        f"{OUTLIER_FRACTION * 100:.0f}% outliers; {N_VAL} independent validation poses x "
        f"{len(LOAD_VAL_KG)} payloads.\n"
        "- **Pipeline**: load-differential joint compliance identification -> compliance-aware "
        "geometric calibration; strict ablation against a rigid geometric fit on the same data.\n"
        "- **Identifiability**: 22 of 24 modified-DH directions are observable with this target; "
        "the two null directions are the parallel shoulder/elbow axial-offset gauge. Individual "
        "MDH estimates in parameters.csv are one representative solution; use held-out residuals, "
        "not individual parameter recovery, to judge calibration.\n"
        "- **Scope**: quasi-static rigid-link kinematics + lumped joint compliance; no harmonic-drive "
        "dynamics, backlash, friction, thermal drift, tracker/base or tool-plate miscalibration.\n",
        encoding="utf-8",
    )

    if not args.simulate_only:
        render_figures(media_data, image_dir)
        render_poster(media_data, image_dir)
        render_video(
            media_data,
            image_dir,
            video_dir,
            skip_video=args.skip_video,
            max_frames=args.max_frames,
            preview_frame=args.preview_frame,
        )

    print("Outputs written to:", data_dir, flush=True)
    robot.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
