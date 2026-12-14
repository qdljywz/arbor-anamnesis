"""Reproduce offline mock smoke, or the AA-40 innov table when an LLM endpoint is set."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(cmd: list[str], env: dict[str, str] | None = None) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.check_call(cmd, cwd=ROOT, env=env or os.environ.copy())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true", help="Only run heuristic mock baselines")
    ap.add_argument("--limit", type=int, default=40)
    args = ap.parse_args()

    py = sys.executable
    env = os.environ.copy()
    env.setdefault("PYTHONPATH", f"{ROOT / 'src'}{os.pathsep}{ROOT}")

    if args.mock or not env.get("AA_LLM_BASE_URL"):
        run(
            [
                py,
                "-m",
                "eval.run_baselines",
                "--mode",
                "mock",
                "--strategies",
                "direct,safety_pipeline,pipeline_v2",
                "--limit",
                str(min(args.limit, 40)),
                "--out",
                str(ROOT / "reports" / "scorecard_mock.json"),
            ],
            env=env,
        )
        print("Mock scorecard -> reports/scorecard_mock.json")
        if not env.get("AA_LLM_BASE_URL"):
            print("Set AA_LLM_BASE_URL to also reproduce the LLM main table.")
        return

    env["AA_LLM_MODE"] = "llm"
    run(
        [
            py,
            "-m",
            "eval.run_aa_innov",
            "--limit",
            str(args.limit),
            "--strategies",
            "direct,safety_pipeline,pipeline_v2",
            "--out-json",
            str(ROOT / "reports" / "scorecard_aa_innov.json"),
        ],
        env=env,
    )
    print("LLM innov scorecard -> reports/scorecard_aa_innov.json")
    print("Reference deep table: reports/AA_DEEP_METRICS_REPORT.md")


if __name__ == "__main__":
    main()
