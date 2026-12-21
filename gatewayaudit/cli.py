"""Command line entry point for the deployment audit."""

from __future__ import annotations

import argparse
import json
import sys

from .rules import SEVERITY_ORDER, audit
from .spec import SpecError, load_spec

SEVERITIES = ("high", "medium", "low")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gatewayaudit",
        description="Audit an OCI API Gateway deployment specification.",
    )
    parser.add_argument("spec", help="deployment specification JSON")
    parser.add_argument(
        "--fail-on",
        choices=("none",) + SEVERITIES,
        default="none",
        help="exit 2 when a finding at this severity or worse is present",
    )
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        deployment = load_spec(args.spec)
    except SpecError as exc:
        print(f"gatewayaudit: {exc}", file=sys.stderr)
        return 1

    findings = audit(deployment)
    counts: dict[str, int] = {}
    for finding in findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1

    if args.json:
        print(
            json.dumps(
                {
                    "deployment": deployment.display_name,
                    "routes": len(deployment.routes),
                    "counts": counts,
                    "findings": [finding.as_dict() for finding in findings],
                },
                indent=2,
            )
        )
    else:
        print(
            f"{deployment.display_name}: {len(deployment.routes)} routes, "
            f"{len(findings)} findings "
            + " ".join(f"{name}={counts[name]}" for name in SEVERITIES if name in counts)
        )
        for finding in findings:
            print(f"  [{finding.severity}] {finding.code} {finding.target}: {finding.message}")
        if not findings:
            print("  no findings")

    if args.fail_on != "none":
        limit = SEVERITIES.index(args.fail_on)
        if any(SEVERITIES.index(f.severity) <= limit for f in findings):
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
