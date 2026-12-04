#!/usr/bin/env python3
"""Verify self-contained MuJoCo showcase simulations reproduce committed metrics.json and LF CSVs.

Usage:
    python3 scripts/verify_simulations.py
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

CASES = (
    ("scripts/generate_contact_failure_showcase.py", "contact-failure-replay", "trajectory.csv"),
    ("scripts/generate_vla_bridge_showcase.py", "vla-control-bridge", "trajectory.csv"),
    ("scripts/generate_calibration_showcase.py", "absolute-accuracy-calibration", "validation.csv"),
)


def assert_close_tree(expected: object, actual: object, path: str, tol: float = 1e-9) -> None:
    if isinstance(expected, dict) and isinstance(actual, dict):
        assert set(expected) == set(actual), f"{path}: key mismatch {set(expected)} != {set(actual)}"
        for key in expected:
            assert_close_tree(expected[key], actual[key], f"{path}.{key}", tol)
    elif isinstance(expected, list) and isinstance(actual, list):
        assert len(expected) == len(actual), f"{path}: list length mismatch"
        for idx, (e_item, a_item) in enumerate(zip(expected, actual)):
            assert_close_tree(e_item, a_item, f"{path}[{idx}]", tol)
    elif isinstance(expected, (int, float)) and not isinstance(expected, bool):
        assert isinstance(actual, (int, float)) and not isinstance(actual, bool), f"{path}: expected number"
        diff = abs(float(expected) - float(actual))
        assert diff <= tol * max(1.0, abs(float(expected))), f"{path}: {actual} != {expected} (diff={diff})"
    else:
        assert expected == actual, f"{path}: {actual!r} != {expected!r}"


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="verify-sims-") as tmp:
        out_root = Path(tmp)
        for script_rel, slug, csv_name in CASES:
            script = ROOT / script_rel
            subprocess.run(
                [sys.executable, str(script), "--simulate-only", "--output-root", str(out_root)],
                check=True,
                cwd=ROOT,
            )
            committed_dir = ROOT / "public/assets/data" / slug
            fresh_dir = out_root / "assets/data" / slug

            committed_meta = json.loads((committed_dir / "metrics.json").read_text(encoding="utf-8"))
            fresh_meta = json.loads((fresh_dir / "metrics.json").read_text(encoding="utf-8"))

            assert committed_meta["generator"]["sha256"] == fresh_meta["generator"]["sha256"], (
                f"{slug}: generator sha256 mismatch"
            )
            assert_close_tree(committed_meta["methods"], fresh_meta["methods"], f"{slug}.methods")

            committed_csv = (committed_dir / csv_name).read_bytes()
            assert b"\r" not in committed_csv, f"{slug}: committed {csv_name} contains CR bytes"
            fresh_csv = (fresh_dir / csv_name).read_bytes()
            assert committed_csv == fresh_csv, f"{slug}: {csv_name} differs from deterministic regeneration"

            print(f"[OK] {slug}: deterministic metrics & CSV match committed artifacts")

    # Domain invariants check
    contact_meta = json.loads((ROOT / "public/assets/data/contact-failure-replay/metrics.json").read_text())
    tank = contact_meta["methods"]["energy_tank"]
    assert tank["verdict"] == "STABLE", f"Expected STABLE energy_tank, got {tank['verdict']}"
    assert tank["min_valve_gain"] < 0.05 and tank["valve_throttle_steps"] > 0, (
        "Energy tank valve must actively throttle in ablation"
    )

    bridge_meta = json.loads((ROOT / "public/assets/data/vla-control-bridge/metrics.json").read_text())
    assert bridge_meta["methods"]["guarded"]["max_envelope_violation_mm"] == 0.0, (
        "Guarded VLA bridge must not violate workspace safety envelope"
    )
    calibration_meta = json.loads(
        (ROOT / "public/assets/data/absolute-accuracy-calibration/metrics.json").read_text()
    )
    assert calibration_meta["identifiability"]["rank"] == 22, (
        "Expected 22 identifiable MDH directions"
    )
    assert calibration_meta["compliance"]["identifiable_joints"] == [2, 3, 4, 5], (
        "Expected joints 2-5 to be identifiable from the load differential"
    )
    for load in ("0.0", "2.0", "4.0"):
        nominal = calibration_meta["methods"]["nominal"]["per_load"][load]["position_rms_mm"]
        rigid = calibration_meta["methods"]["rigid"]["per_load"][load]["position_rms_mm"]
        compliant = calibration_meta["methods"]["compliant"]["per_load"][load]["position_rms_mm"]
        assert compliant < rigid < nominal, (
            f"Calibration invariant failed at {load} kg: {compliant} < {rigid} < {nominal}"
        )
    print("[OK] All ablation, safety, and calibration invariants verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
