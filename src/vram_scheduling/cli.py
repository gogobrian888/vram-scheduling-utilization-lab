"""Command-line interface for vram-scheduling-utilization-lab."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .charts import write_all_svg_charts
from .model import (
    run_all_audits,
    run_batch_sensitivity,
    run_full_report,
    run_kv_isolation,
    run_oom_isolation,
    run_strategy_comparison,
    compute_shapley_attribution,
    STRATEGIES,
)


def _format_markdown_report(report: dict) -> str:
    lines: list[str] = [
        "# VRAM Scheduling & Utilization Simulation Report",
        "",
        "## Table 1: Four VRAM Scheduling Strategies",
        "",
        "| Strategy | H | b | k | o | rho | Changeover % | Calendar Util % | Window Eff % | Monthly Tasks | Unit Cost (TWD) | Break-even (mo) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in report["table1_strategies"]:
        lines.append(
            f"| {r['strategy_name']} | {r['H']:.0f} | {r['b']} | {r['k']:.2f} | {r['o']:.2f} | {r['rho']:.2f} "
            f"| {r['changeover_overhead_pct']:.2f} | {r['effective_utilization_pct']:.2f} "
            f"| {r['within_window_efficiency_pct']:.2f} | {r['monthly_tasks']:.1f} "
            f"| {r['unit_task_cost_twd']:.2f} | {r['break_even_months']:.2f} |"
        )

    lines.extend(
        [
            "",
            "## Table 2: Homogeneous Batch-Size Sensitivity (H=18, k=1.00, o=0.02, rho=0.75)",
            "",
            "| Batch Size b | Changeover Overhead % | Effective Utilization % | Monthly Tasks | Unit Cost (TWD) |",
            "|---:|---:|---:|---:|---:|",
        ]
    )
    for r in report["table2_batch_sensitivity"]:
        lines.append(
            f"| {r['b']} | {r['changeover_overhead_pct']:.2f} | {r['effective_utilization_pct']:.2f} "
            f"| {r['monthly_tasks']:.1f} | {r['unit_task_cost_twd']:.2f} |"
        )

    lines.extend(
        [
            "",
            "## Table 3: OOM Failure-Rate Isolation (b=5, H=16, k=1.05, rho=0.65)",
            "",
            "| OOM Fraction o | Effective Utilization % | Monthly Tasks | Break-even (mo) |",
            "|---:|---:|---:|---:|",
        ]
    )
    for r in report["table3_oom_isolation"]:
        lines.append(
            f"| {r['o']:.2f} | {r['effective_utilization_pct']:.2f} | {r['monthly_tasks']:.1f} | {r['break_even_months']:.2f} |"
        )

    lines.extend(
        [
            "",
            "## Table 4: KV-Cache Slowdown Isolation (b=5, H=16, o=0.04, rho=0.65)",
            "",
            "| KV Slowdown k | Effective Utilization % | Monthly Tasks | Break-even (mo) |",
            "|---:|---:|---:|---:|",
        ]
    )
    for r in report["table4_kv_isolation"]:
        lines.append(
            f"| {r['k']:.2f} | {r['effective_utilization_pct']:.2f} | {r['monthly_tasks']:.1f} | {r['break_even_months']:.2f} |"
        )

    lines.extend(
        [
            "",
            "## Table 5: Exact Shapley Attribution of Utilization Gain",
            "",
            "| Transition | Total Delta (pp) | Window H (pp / %) | Batching b (pp / %) | KV Buffer k (pp / %) | Eviction o (pp / %) |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for s in report["table5_shapley_attribution"]:
        cp = s["contributions_pp"]
        cs = s["contributions_share_pct"]
        lines.append(
            f"| {s['transition']} | +{s['total_delta_pp']:.2f} "
            f"| +{cp['H']:.2f} ({cs['H']:.1f}%) "
            f"| +{cp['b']:.2f} ({cs['b']:.1f}%) "
            f"| +{cp['k']:.2f} ({cs['k']:.1f}%) "
            f"| +{cp['o']:.2f} ({cs['o']:.1f}%) |"
        )

    lines.extend(
        [
            "",
            f"## Deterministic Audits ({report['audits_passed']}/{report['audits_total']} PASSED)",
            "",
        ]
    )
    for a in report["audits"]:
        mark = "PASS" if a["passed"] else "FAIL"
        lines.append(f"- [{mark}] {a['check']}: {a['detail']}")

    return "\n".join(lines) + "\n"


def cmd_run() -> int:
    report = run_full_report()
    print(_format_markdown_report(report))
    return 0 if report["audits_passed"] == report["audits_total"] else 1


def cmd_audit() -> int:
    checks = run_all_audits()
    passed = 0
    for name, ok, detail in checks:
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {name} -- {detail}")
        if ok:
            passed += 1
    print(f"\nAudit summary: {passed}/{len(checks)} PASSED")
    return 0 if passed == len(checks) else 1


def cmd_plot(output_dir: str) -> int:
    p1, p2 = write_all_svg_charts(output_dir)
    print(f"Generated:\n  - {p1}\n  - {p2}")
    return 0


def cmd_export(json_path: str | None, md_path: str | None) -> int:
    report = run_full_report()
    if json_path:
        Path(json_path).write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"Wrote JSON report: {json_path}")
    if md_path:
        Path(md_path).write_text(_format_markdown_report(report), encoding="utf-8")
        print(f"Wrote Markdown report: {md_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="vram-sched",
        description="Dual-machine local AI VRAM scheduling, batching, and utilization simulation CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("run", help="Print full tables and audit summary.")
    sub.add_parser("audit", help="Run all 10 deterministic verification assertions.")
    p_plot = sub.add_parser("plot", help="Generate publication-grade English SVG figures.")
    p_plot.add_argument("--output-dir", default="assets", help="Target directory for SVG charts.")
    p_exp = sub.add_parser("export", help="Export full simulation report to JSON and/or Markdown.")
    p_exp.add_argument("--json", dest="json_path", help="Output JSON file path.")
    p_exp.add_argument("--md", dest="md_path", help="Output Markdown file path.")

    args = parser.parse_args(argv)
    if args.command == "run":
        return cmd_run()
    if args.command == "audit":
        return cmd_audit()
    if args.command == "plot":
        return cmd_plot(args.output_dir)
    if args.command == "export":
        return cmd_export(args.json_path, args.md_path)
    return 1


if __name__ == "__main__":
    sys.exit(main())
