#!/usr/bin/env python3
"""Reproduce a bounded dual Kinova velocity-QP experiment and its website media.

    python scripts/generate_dual_arm_showcase.py --simulate-only
    MUJOCO_GL=egl python scripts/generate_dual_arm_showcase.py

Requires an external, unmodified MuJoCo Menagerie-style kinova_gen3 model directory
(default: ../dual_arm/models/kinova_gen3), MuJoCo, numpy, scipy, Pillow and ffmpeg.
This is explicitly a KINEMATIC CONTROL REPLAY (q += dt * qdot; mj_forward), not a
physics/servo or grasp experiment. No payload, weld, contact or collision task is
used. The visual dashed line is only a relative-position annotation.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone

os.environ.setdefault("MUJOCO_GL", "egl")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import mujoco
import numpy as np
from scipy import __version__ as scipy_version
from scipy.optimize import Bounds, LinearConstraint, minimize

SLUG = "dual-arm-constraints"
DT = 0.01
DURATION = 12.0
VELOCITY_LIMITS = np.r_[np.full(7, 0.06), np.full(7, 0.60)]
HOME = np.tile([0, 0.26179939, np.pi, -2.26892803, 0, 0.95993109, np.pi / 2], 2)
CENTER_GAIN = 4.0
RELATIVE_GAIN = 8.0
ORIENTATION_GAIN = 2.0
ORIENTATION_LENGTH = 0.10
REGULARIZATION = 1e-5
SOFT_RELATIVE_WEIGHT = 1.0
SITE_NAMES = ("left_pinch_site", "right_pinch_site")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scene_xml(model_root: Path) -> str:
    # MuJoCo attach imports all model assets and actuators without changing source.
    path = str(model_root / "gen3.xml").replace("&", "&amp;").replace('"', "&quot;")
    return f'''<mujoco model="dual_kinova_kinematic_replay">
  <compiler angle="radian"/>
  <option gravity="0 0 0" timestep="{DT}"/>
  <visual><global offwidth="620" offheight="394"/><quality shadowsize="2048"/>
    <headlight ambient=".4 .4 .4" diffuse=".7 .7 .7" specular=".25 .25 .25"/>
    <rgba haze=".055 .075 .105 1"/></visual>
  <asset><model name="kinova" file="{path}"/>
    <texture name="ground" type="2d" builtin="checker" rgb1=".10 .13 .18" rgb2=".115 .145 .19" width="256" height="256"/>
    <material name="ground" texture="ground" texrepeat="8 8" reflectance=".1"/>
  </asset>
  <worldbody>
    <light pos="1 -1 3" dir="-.3 .2 -1" diffuse=".8 .8 .8"/>
    <geom type="plane" size="5 5 .05" material="ground" contype="0" conaffinity="0"/>
    <geom type="cylinder" pos="0 .63 .125" size=".13 .125" rgba=".18 .24 .31 1" contype="0" conaffinity="0"/>
    <geom type="cylinder" pos="0 -.63 .125" size=".13 .125" rgba=".18 .24 .31 1" contype="0" conaffinity="0"/>
    <body name="left_mount" pos="0 .63 .25" quat=".70710678 0 0 -.70710678"><attach model="kinova" body="base_link" prefix="left_"/></body>
    <body name="right_mount" pos="0 -.63 .25" quat=".70710678 0 0 .70710678"><attach model="kinova" body="base_link" prefix="right_"/></body>
  </worldbody>
</mujoco>'''


def desired(center_initial: np.ndarray, t: float) -> tuple[np.ndarray, np.ndarray]:
    a = 2 * np.pi * t / DURATION
    offset = np.array([.14 * np.sin(a), .025 * (1 - np.cos(a)), .04 * np.sin(2 * a)])
    velocity = np.array([.14 * np.cos(a), .025 * np.sin(a), .08 * np.cos(2 * a)]) * 2 * np.pi / DURATION
    return center_initial + offset, velocity


def simulate(model: mujoco.MjModel, method: str) -> tuple[dict, dict]:
    strict = method == "strict"
    data = mujoco.MjData(model)
    data.qpos[:] = HOME
    mujoco.mj_forward(model, data)
    sites = [model.site(name).id for name in SITE_NAMES]
    initial_positions = data.site_xpos[sites].copy()
    relative_initial = initial_positions[1] - initial_positions[0]
    center_initial = initial_positions.mean(axis=0)
    rotation_initial = data.site_xmat[sites].reshape(2, 3, 3).copy()
    q_low = np.where(model.jnt_limited, model.jnt_range[:, 0], -np.inf)
    q_high = np.where(model.jnt_limited, model.jnt_range[:, 1], np.inf)
    records = {key: [] for key in ("t_s", "q_rad", "qdot_rad_s", "left_position_m", "right_position_m", "center_target_m", "relative_error_mm", "center_tracking_error_mm", "relative_velocity_residual_m_s", "velocity_bound_violation_rad_s", "position_bound_violation_rad", "solver_success", "solver_iterations", "left_speed_saturation_fraction")}
    for step in range(round(DURATION / DT)):
        t = step * DT
        target, feedforward = desired(center_initial, t)
        points = data.site_xpos[sites].copy()
        center = points.mean(axis=0)
        relative_error = points[1] - points[0] - relative_initial
        jacobians = []
        for site in sites:
            position_jacobian, rotation_jacobian = np.zeros((3, 14)), np.zeros((3, 14))
            mujoco.mj_jacSite(model, data, position_jacobian, rotation_jacobian, site)
            jacobians.append((position_jacobian, rotation_jacobian))
        jc = .5 * (jacobians[0][0] + jacobians[1][0])
        jr = jacobians[1][0] - jacobians[0][0]
        center_velocity = feedforward + CENTER_GAIN * (target - center)
        relative_velocity = -RELATIVE_GAIN * relative_error
        orientation_jacobian = np.concatenate([j[1] for j in jacobians], axis=0)
        orientation_velocity = []
        for arm in range(2):
            rotation = data.site_xmat[sites[arm]].reshape(3, 3)
            error = .5 * sum(np.cross(rotation[:, i], rotation_initial[arm][:, i]) for i in range(3))
            orientation_velocity.extend(ORIENTATION_GAIN * error)
        a = np.vstack([jc, ORIENTATION_LENGTH * orientation_jacobian])
        b = np.r_[center_velocity, ORIENTATION_LENGTH * np.array(orientation_velocity)]
        if not strict:
            a = np.vstack([a, np.sqrt(SOFT_RELATIVE_WEIGHT) * jr])
            b = np.r_[b, np.sqrt(SOFT_RELATIVE_WEIGHT) * relative_velocity]
        h = a.T @ a + REGULARIZATION * np.eye(14)
        f = -a.T @ b
        low = np.maximum(-VELOCITY_LIMITS, (q_low - data.qpos) / DT)
        high = np.minimum(VELOCITY_LIMITS, (q_high - data.qpos) / DT)
        result = minimize(lambda v: .5 * v @ h @ v + f @ v, np.zeros(14),
                          jac=lambda v: h @ v + f, method="SLSQP", bounds=Bounds(low, high),
                          constraints=[LinearConstraint(jr, relative_velocity, relative_velocity)] if strict else [],
                          options={"ftol": 1e-11, "maxiter": 100})
        residual = float(np.max(np.abs(jr @ result.x - relative_velocity)))
        bound_violation = float(max(0., np.max(low - result.x), np.max(result.x - high)))
        if not result.success or bound_violation > 1e-8 or (strict and residual > 1e-7):
            raise RuntimeError(f"{method} step {step}: {result.message}; equality residual={residual}; bound violation={bound_violation}")
        # Do not clip or project the solved velocity: retain the audited QP result.
        data.qpos[:] += DT * result.x
        mujoco.mj_forward(model, data)
        observed = data.site_xpos[sites].copy()
        observed_target, _ = desired(center_initial, t + DT)
        position_violation = float(max(0., np.max(q_low - data.qpos), np.max(data.qpos - q_high)))
        if position_violation > 1e-8:
            raise RuntimeError(f"{method} position limit violation at step {step}")
        values = {"t_s": t + DT, "q_rad": data.qpos.copy(), "qdot_rad_s": result.x,
                  "left_position_m": observed[0], "right_position_m": observed[1], "center_target_m": observed_target,
                  "relative_error_mm": 1000 * np.linalg.norm(observed[1] - observed[0] - relative_initial),
                  "center_tracking_error_mm": 1000 * np.linalg.norm(observed.mean(axis=0) - observed_target),
                  "relative_velocity_residual_m_s": residual, "velocity_bound_violation_rad_s": bound_violation,
                  "position_bound_violation_rad": position_violation, "solver_success": bool(result.success),
                  "solver_iterations": result.nit,
                  "left_speed_saturation_fraction": np.mean(np.isclose(np.abs(result.x[:7]), VELOCITY_LIMITS[:7], atol=1e-5))}
        for key, value in values.items():
            records[key].append(value)
    arrays = {key: np.asarray(value) for key, value in records.items()}
    metrics = {"samples": len(arrays["t_s"]), "solver_successes": int(arrays["solver_success"].sum()),
               "relative_error_mean_mm": float(arrays["relative_error_mm"].mean()),
               "relative_error_peak_mm": float(arrays["relative_error_mm"].max()),
               "center_tracking_error_mean_mm": float(arrays["center_tracking_error_mm"].mean()),
               "center_tracking_error_peak_mm": float(arrays["center_tracking_error_mm"].max()),
               "relative_velocity_residual_max_m_s": float(arrays["relative_velocity_residual_m_s"].max()),
               "velocity_bound_violation_max_rad_s": float(arrays["velocity_bound_violation_rad_s"].max()),
               "position_bound_violation_max_rad": float(arrays["position_bound_violation_rad"].max()),
               "left_speed_saturation_fraction": float(arrays["left_speed_saturation_fraction"].mean()),
               "observed_max_joint_speed_rad_s": arrays["qdot_rad_s"].__abs__().max(axis=0).tolist(),
               "solver_iterations_max": int(arrays["solver_iterations"].max())}
    return arrays, {"metrics": metrics, "initial_q_rad": HOME.tolist(),
                    "initial_left_position_m": initial_positions[0].tolist(), "initial_right_position_m": initial_positions[1].tolist(),
                    "initial_relative_position_m": relative_initial.tolist(), "initial_center_m": center_initial.tolist()}


def write_csv(path: Path, runs: dict) -> None:
    columns = ["method"]
    first = next(iter(runs.values()))
    for key, values in first.items():
        columns.extend([key] if values.ndim == 1 else [f"{key}_{i}" for i in range(values.shape[1])])
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        for method, arrays in runs.items():
            for i in range(len(arrays["t_s"])):
                row = [method]
                for values in arrays.values():
                    row.extend([values[i].item()] if values.ndim == 1 else values[i].tolist())
                writer.writerow(row)


def render(model: mujoco.MjModel, runs: dict, summaries: dict, image_dir: Path, video_dir: Path, temp_dir: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont
    font_path = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    if not Path(font_path).is_file():
        raise FileNotFoundError("Noto Sans CJK font required for labeled Chinese output: " + font_path)
    fonts = {size: ImageFont.truetype(font_path, size) for size in (14, 15, 16, 17, 18, 20, 22, 26, 29)}
    colors = {"strict": (66, 221, 206), "weighted": (255, 181, 80)}
    canvas_width, canvas_height, panel_width, panel_height = 1280, 720, 620, 394
    renderer = mujoco.Renderer(model, height=panel_height, width=panel_width)
    camera = mujoco.MjvCamera()
    mujoco.mjv_defaultCamera(camera)
    camera.lookat[:] = [0, 0, .48]
    camera.distance, camera.azimuth, camera.elevation = 2.22, 138, -23
    option = mujoco.MjvOption()
    option.geomgroup[3] = 0  # collision meshes overlap visual meshes; no collision test is run.
    option.sitegroup[:] = 0
    render_data = mujoco.MjData(model)
    sites = [model.site(name).id for name in SITE_NAMES]

    def add_sphere(position, radius, rgba):
        scene = renderer.scene
        if scene.ngeom >= scene.maxgeom:
            raise RuntimeError("render geometry budget exhausted")
        mujoco.mjv_initGeom(scene.geoms[scene.ngeom], mujoco.mjtGeom.mjGEOM_SPHERE,
                           np.array([radius, 0, 0]), np.asarray(position), np.eye(3).ravel(), np.array(rgba, dtype=np.float32))
        scene.ngeom += 1

    def image_at(method, index):
        arrays = runs[method]
        render_data.qpos[:] = arrays["q_rad"][index]
        mujoco.mj_forward(model, render_data)
        renderer.update_scene(render_data, camera=camera, scene_option=option)
        points = render_data.site_xpos[sites].copy()
        color = np.r_[np.array(colors[method]) / 255, 1.]
        # Dots, rather than an apparent solid payload, mark world-relative displacement.
        for u in np.linspace(0, 1, 19):
            add_sphere((1 - u) * points[0] + u * points[1], .003, color)
        for point in points:
            add_sphere(point, .013, color)
        initial = np.array([summaries[method]["initial_left_position_m"], summaries[method]["initial_right_position_m"]])
        center0 = np.array(summaries[method]["initial_center_m"])
        for point in initial + arrays["center_target_m"][index] - center0:
            add_sphere(point, .009, [1., .9, .65, .85])
        return Image.fromarray(renderer.render())

    chart = (72, 585, 1208, 674)
    ymax = 7.0
    poster_frame = round(3.0 * 30)
    video_path = video_dir / "dual-arm-comparison.mp4"
    command = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
               "-pix_fmt", "rgb24", "-s", "1280x720", "-r", "30", "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(video_path)]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    try:
        for frame in range(round(DURATION * 30)):
            index = min(round((frame + 1) * len(runs["strict"]["t_s"]) / (DURATION * 30)) - 1, len(runs["strict"]["t_s"]) - 1)
            image = Image.new("RGB", (canvas_width, canvas_height), (10, 16, 25))
            draw = ImageDraw.Draw(image)
            draw.text((20, 8), "双臂约束控制：严格等式 vs 加权融合", font=fonts[29], fill=(237, 243, 250))
            draw.text((22, 48), "MuJoCo 运动学回放  ·  2 × Kinova Gen3 / 14 DOF  ·  左 0.06 / 右 0.60 rad/s（两组相同）", font=fonts[16], fill=(165, 182, 204))
            draw.text((1140, 14), f'{runs["strict"]["t_s"][index]:05.2f} / 12 s', font=fonts[16], fill=(201, 215, 232))
            for panel, method in enumerate(("strict", "weighted")):
                x = 14 + panel * 632
                image.paste(image_at(method, index), (x, 78))
                draw = ImageDraw.Draw(image)
                label = "严格相对平移等式" if method == "strict" else "加权相对平移目标  w = 1"
                draw.rounded_rectangle((x + 12, 90, x + 370, 123), radius=6, fill=(13, 24, 35))
                draw.text((x + 23, 92), label, font=fonts[20], fill=colors[method])
                current_relative = runs[method]["relative_error_mm"][index]
                current_center = runs[method]["center_tracking_error_mm"][index]
                draw.text((x + 16, 478), f"相对位移误差  {current_relative:.3f} mm", font=fonts[22], fill=colors[method])
                draw.text((x + 16, 511), f"中心跟踪误差  {current_center:.2f} mm", font=fonts[18], fill=(200, 212, 228))
                m = summaries[method]["metrics"]
                draw.text((x + 16, 541), f'全程峰值：相对 {m["relative_error_peak_mm"]:.3f} mm  /  中心 {m["center_tracking_error_peak_mm"]:.2f} mm', font=fonts[15], fill=(147, 166, 190))
            draw.text((22, 565), "相对位移误差 / mm", font=fonts[14], fill=(160, 178, 200))
            for yval in (0, 2, 4, 6):
                y = chart[3] - yval / ymax * (chart[3] - chart[1])
                draw.line((chart[0], y, chart[2], y), fill=(36, 48, 66), width=1)
                draw.text((45, y - 9), str(yval), font=fonts[14], fill=(142, 160, 183))
            for method in ("strict", "weighted"):
                arrays = runs[method]
                indices = list(range(0, index + 1, 3))
                if indices[-1] != index:
                    indices.append(index)
                line = [(chart[0] + arrays["t_s"][j] / DURATION * (chart[2] - chart[0]), chart[3] - arrays["relative_error_mm"][j] / ymax * (chart[3] - chart[1])) for j in indices]
                if len(line) > 1:
                    draw.line(line, fill=colors[method], width=3)
            for t in (0, 3, 6, 9, 12):
                draw.text((chart[0] + t / DURATION * (chart[2] - chart[0]) - 5, 675), str(t), font=fonts[14], fill=(142, 160, 183))
            draw.text((20, 700), "点线＝虚拟相对位移标记，不承载载荷  ·  浅黄点＝参考末端  ·  不含动力学、抓取或碰撞约束验证", font=fonts[14], fill=(157, 176, 199))
            if frame == poster_frame:
                image.save(image_dir / "poster.webp", quality=93)
                image.save(temp_dir / "preview.png")
            process.stdin.write(image.tobytes())
            if frame % 60 == 0:
                print(f"rendered {frame + 1}/360 frames", flush=True)
        process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError("ffmpeg failed")
    except BaseException:
        if process.poll() is None:
            process.terminate()
        raise
    finally:
        renderer.close()


def main() -> int:
    site = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-root", type=Path, default=site.parent / "dual_arm/models/kinova_gen3")
    parser.add_argument("--simulate-only", action="store_true", help="Write audited metrics/CSV without rendering video")
    parser.add_argument("--output-root", type=Path, default=site / "public", help="Website public root, or a scratch directory")
    parser.add_argument("--work-dir", type=Path, help="Optional scratch directory for a PNG preview (default /tmp)")
    args = parser.parse_args()
    model_root = args.model_root.resolve()
    if not (model_root / "gen3.xml").is_file() or not (model_root / "LICENSE").is_file():
        parser.error("--model-root must contain gen3.xml, assets, and LICENSE")
    output = args.output_root.resolve()
    data_dir, image_dir, video_dir = (output / "assets/data" / SLUG, output / "assets/img/projects" / SLUG, output / "assets/videos" / SLUG)
    for path in (data_dir, image_dir, video_dir):
        path.mkdir(parents=True, exist_ok=True)
    xml = scene_xml(model_root)
    model = mujoco.MjModel.from_xml_string(xml)
    if model.nq != 14 or model.nv != 14:
        raise RuntimeError("Expected two scalar seven-joint arms")
    runs, summaries = {}, {}
    for method in ("strict", "weighted"):
        runs[method], summaries[method] = simulate(model, method)
        print(method, json.dumps(summaries[method]["metrics"], ensure_ascii=False), flush=True)
    model_files = [model_root / "gen3.xml", *sorted((model_root / "assets").glob("*"))]
    manifest = {str(path.relative_to(model_root)): sha256(path) for path in model_files if path.is_file()}
    metadata = {
        "schema_version": 1, "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "experiment": "Bounded dual-arm velocity QP: hard world-relative translation equality versus weighted soft target",
        "execution": "kinematic_control_replay", "integration": "q[k+1] = q[k] + dt*qdot[k]; MuJoCo mj_forward, no mj_step",
        "scope": "World-frame relative translation only; individual end-effector orientation is a soft target. No payload, weld, dynamics, grasp, or collision task/test.",
        "duration_s": DURATION, "control_dt_s": DT, "degrees_of_freedom": 14,
        "velocity_limits_rad_s": VELOCITY_LIMITS.tolist(),
        "limited_joint_indices_zero_based": np.flatnonzero(model.jnt_limited).tolist(),
        "limited_joint_ranges_rad": {str(i): model.jnt_range[i].tolist() for i in np.flatnonzero(model.jnt_limited)},
        "task": {"center_initial_plus_m": "[0.14 sin(2*pi*t/12), 0.025(1-cos(2*pi*t/12)), 0.04 sin(4*pi*t/12)]",
                 "center_gain_per_s": CENTER_GAIN, "relative_gain_per_s": RELATIVE_GAIN, "orientation_gain_per_s": ORIENTATION_GAIN,
                 "orientation_length_scale_m_per_rad": ORIENTATION_LENGTH, "soft_relative_weight": SOFT_RELATIVE_WEIGHT,
                 "regularization": REGULARIZATION,
                 "strict_constraint": "(Jp_R-Jp_L)*qdot = -relative_gain*((p_R-p_L)-(p_R0-p_L0))",
                 "objective": "0.5||Jc*v-vc||^2 + 0.5*orientation_length^2*||Jomega*v-vomega||^2 + 0.5*regularization*||v||^2; weighted adds 0.5*w_rel*||Jr*v-vr||^2",
                 "deliberate_conflict": "The left arm has one-tenth the right arm joint velocity limit in BOTH controllers. This fixed scenario demonstrates a tradeoff; it is not a general benchmark of all weighted QP tuning."},
        "solver": {"name": "SciPy SLSQP", "ftol": 1e-11, "maxiter": 100, "warm_start": False, "hard_equality_acceptance_m_s": 1e-7, "bound_acceptance": 1e-8, "on_failure": "abort; no clipping or fallback"},
        "versions": {"python": platform.python_version(), "mujoco": mujoco.__version__, "numpy": np.__version__, "scipy": scipy_version},
        "generator": {"file": "scripts/generate_dual_arm_showcase.py", "sha256": sha256(Path(__file__))},
        "model": {"source": "Local unmodified kinova_gen3 model, derived from MuJoCo Menagerie / Kinova ros_kortex", "source_url": "https://github.com/google-deepmind/mujoco_menagerie/tree/main/kinova_gen3", "license": "BSD-3-Clause; Copyright (c) 2018, Kinova inc.", "files_sha256": manifest, "manifest_sha256": hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()},
        "methods": summaries,
    }
    (data_dir / "metrics.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(data_dir / "trajectory.csv", runs)
    shutil.copyfile(model_root / "LICENSE", data_dir / "MODEL-LICENSE.txt")
    (data_dir / "README.md").write_text("""# Dual-arm velocity QP showcase\n\nGenerated by `scripts/generate_dual_arm_showcase.py`. This is MuJoCo **kinematic control replay**, not physics/servo/grasp validation. Two unmodified seven-axis Kinova Gen3 models are mounted facing one another. A dotted virtual endpoint connector has no physical load.\n\nBoth methods use the same initial state, 12-second center target, 100 Hz forward-Euler integration, hard joint position bounds, left 0.06 rad/s and right 0.60 rad/s velocity bounds. Strict mode enforces a three-dimensional world-relative translation velocity equality; weighted mode adds the same residual to its objective with weight 1. Individual endpoint orientation is a soft target scaled by 0.10 m/rad. Relative displacement preservation is not an SE(3) relative-pose claim.\n\n`trajectory.csv` contains post-integration observations at `t_s`, actual joint positions and preceding solved velocities, endpoint positions, center reference, errors, solver status/iterations and bound/equality residuals. Initial values, exact objectives, gains, dependency versions, generator SHA256 and model-file SHA256 values are in `metrics.json`. Soft-mode relative velocity residual is task deviation, not solver infeasibility.\n\nRun `python scripts/generate_dual_arm_showcase.py --model-root /path/to/kinova_gen3 --simulate-only` for metrics and CSV, or omit `--simulate-only` for H.264 video and WebP poster. Requires Python with mujoco/numpy/scipy/Pillow, ffmpeg and Noto Sans CJK. Rendering uses EGL by default. On Linux systems with an incompatible conda C++ runtime, launch with `LD_PRELOAD=/usr/lib/x86_64-linux-gnu/libstdc++.so.6 MUJOCO_GL=egl`.\n\nModel source: local `dual_arm/models/kinova_gen3`, in MuJoCo Menagerie format, derived from Kinova ros_kortex. Model: https://github.com/google-deepmind/mujoco_menagerie/tree/main/kinova_gen3 . Upstream URDF: https://github.com/Kinovarobotics/ros_kortex/tree/noetic-devel/kortex_description . Copyright (c) 2018, Kinova inc.; BSD-3-Clause license is reproduced in MODEL-LICENSE.txt. Model files are not redistributed here.\n""", encoding="utf-8")
    if not args.simulate_only:
        work = args.work_dir or Path(tempfile.mkdtemp(prefix="dual-arm-showcase-"))
        work.mkdir(parents=True, exist_ok=True)
        render(model, runs, summaries, image_dir, video_dir, work)
        print("Preview:", work / "preview.png", flush=True)
    print("Outputs:", data_dir, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
