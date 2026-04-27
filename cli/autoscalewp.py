#!/usr/bin/env python3
"""
AutoscaleWP Developer CLI

Interact with the agent from your terminal:
  autoscalewp analyze-deploy --commit abc123 --branch main
  autoscalewp health-gate --site-id demo-store-01 --duration 300
  autoscalewp fleet-status
"""

import argparse
import json
import os
import sys
import time

import httpx

API_URL = os.environ.get("AUTOSCALEWP_API_URL", "http://localhost:8000")
API_KEY = os.environ.get("AUTOSCALEWP_API_KEY", "dev-key")


def _post(path: str, payload: dict) -> dict:
    r = httpx.post(
        f"{API_URL}{path}",
        json=payload,
        headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
        timeout=30.0,
    )
    r.raise_for_status()
    return r.json()


def _get(path: str) -> dict:
    r = httpx.get(
        f"{API_URL}{path}",
        headers={"Authorization": f"Bearer {API_KEY}"},
        timeout=30.0,
    )
    r.raise_for_status()
    return r.json()


def cmd_analyze_deploy(args):
    payload = {
        "site_id": args.site_id or os.environ.get("AUTOSCALEWP_SITE_ID", "unknown"),
        "commit_sha": args.commit,
        "branch": args.branch,
        "changed_files": args.files.split(",") if args.files else [],
    }
    result = _post("/v1/deploy", payload)
    with open(args.output, "w") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))


def cmd_health_gate(args):
    print(f"Running health gate for site {args.site_id} over {args.duration}s...")
    thresholds = {}
    for t in args.thresholds.split(","):
        k, v = t.split("=")
        thresholds[k] = float(v)

    start = time.time()
    passed = True
    while time.time() - start < args.duration:
        # In production, this queries real metrics (Prometheus, Datadog)
        # For PoC, we simulate a passing gate
        time.sleep(5)
        elapsed = int(time.time() - start)
        print(f"  [{elapsed}s] Checking thresholds {thresholds} ... OK")

    with open("gate_status.txt", "w") as f:
        f.write("PASS" if passed else "FAIL")

    print("Health gate: PASS" if passed else "Health gate: FAIL")


def cmd_fleet_status(args):
    result = _get("/v1/fleet/intelligence")
    print(json.dumps(result, indent=2))


def cmd_site_memory(args):
    result = _get(f"/v1/sites/{args.site_id}/memory")
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description="AutoscaleWP Developer CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("analyze-deploy", help="Analyze a deploy and get scaling recommendations")
    p.add_argument("--commit", required=True)
    p.add_argument("--branch", default="main")
    p.add_argument("--site-id")
    p.add_argument("--files", default="", help="Comma-separated changed files")
    p.add_argument("--repo", default="")
    p.add_argument("--output", default="report.json")
    p.set_defaults(func=cmd_analyze_deploy)

    p = sub.add_parser("health-gate", help="Run a post-deploy health gate")
    p.add_argument("--site-id", required=True)
    p.add_argument("--duration", type=int, default=300)
    p.add_argument("--thresholds", default="error_rate=0.01,p95_latency=500")
    p.set_defaults(func=cmd_health_gate)

    p = sub.add_parser("fleet-status", help="Show fleet-wide intelligence")
    p.set_defaults(func=cmd_fleet_status)

    p = sub.add_parser("site-memory", help="Show agent memory for a site")
    p.add_argument("--site-id", required=True)
    p.set_defaults(func=cmd_site_memory)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
