"""Run the executable GROOT end-to-end demo flows."""

from __future__ import annotations

import argparse
from pathlib import Path

from groot.demo_flow import DemoFlowRunner, canonical_demo_result
from groot.query_runtime import LiveQueryRuntime
from groot.query_service import GovernedQueryService


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    parser = argparse.ArgumentParser(prog="groot-demo")
    parser.add_argument(
        "--flow",
        choices=["SOP-RCA-END-TO-END", "RD-CHANGE-RISK-END-TO-END"],
    )
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.live:
        with LiveQueryRuntime(PROJECT_ROOT) as service:
            result = DemoFlowRunner(PROJECT_ROOT, service).run(args.flow)
    else:
        result = DemoFlowRunner(
            PROJECT_ROOT, GovernedQueryService(PROJECT_ROOT)
        ).run(args.flow)
    print(canonical_demo_result(result), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
