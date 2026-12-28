"""Deterministic unit and audit verification suite (unittest & pytest compatible)."""

from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path

from vram_scheduling import (
    STRATEGIES,
    CostParameters,
    ScheduleConfig,
    compute_shapley_attribution,
    run_all_audits,
    run_batch_sensitivity,
    run_kv_isolation,
    run_off_peak_isolation,
    run_oom_isolation,
    run_strategy_comparison,
    run_valuation_scaling,
    simulate_vram_schedule,
)
from vram_scheduling.charts import write_all_svg_charts


class TestVRAMSchedulingModel(unittest.TestCase):
    def test_all_ten_audit_checks_pass(self) -> None:
        checks = run_all_audits()
        self.assertEqual(len(checks), 10)
        for name, ok, detail in checks:
            self.assertTrue(ok, f"Audit failed: {name} ({detail})")

    def test_table1_exact_values(self) -> None:
        rows = run_strategy_comparison()
        expected = [
            ("A", 21.74, 12.32, 49.28, 665.2, 15.47, 4.53),
            ("B", 13.51, 27.03, 54.05, 1459.5, 7.14, 2.06),
            ("C", 6.67, 56.89, 85.33, 3072.0, 3.41, 0.98),
            ("D", 2.44, 71.71, 95.61, 3872.2, 2.71, 0.78),
        ]
        for row, exp in zip(rows, expected):
            sid, phi, eta, win, n30, cost, be = exp
            self.assertEqual(row.strategy_id, sid)
            self.assertAlmostEqual(round(row.changeover_overhead_pct, 2), phi)
            self.assertAlmostEqual(round(row.effective_utilization_pct, 2), eta)
            self.assertAlmostEqual(round(row.within_window_efficiency_pct, 2), win)
            self.assertAlmostEqual(round(row.monthly_tasks, 1), n30)
            self.assertAlmostEqual(round(row.unit_task_cost_twd, 2), cost)
            self.assertAlmostEqual(round(row.break_even_months, 2), be)

    def test_table2_diminishing_marginal_returns(self) -> None:
        rows = {r.batch_size: r for r in run_batch_sensitivity()}
        gain_1_to_5 = rows[5].effective_utilization_pct - rows[1].effective_utilization_pct
        gain_5_to_20 = rows[20].effective_utilization_pct - rows[5].effective_utilization_pct
        self.assertAlmostEqual(round(gain_1_to_5, 2), 14.92)
        self.assertAlmostEqual(round(gain_5_to_20, 2), 3.78)
        self.assertGreater(gain_1_to_5, 3.5 * gain_5_to_20)

    def test_table3_and_table4_erosion_magnitudes(self) -> None:
        oom_rows = run_oom_isolation()
        kv_rows = run_kv_isolation()
        oom_drop = oom_rows[0].effective_utilization_pct - oom_rows[-1].effective_utilization_pct
        kv_drop = kv_rows[0].effective_utilization_pct - kv_rows[-1].effective_utilization_pct
        self.assertAlmostEqual(round(oom_drop, 2), 13.63)
        self.assertAlmostEqual(round(kv_drop, 2), 14.62)

    def test_shapley_attribution_and_eviction_dominance_in_bc(self) -> None:
        sh_ad = compute_shapley_attribution(STRATEGIES[0], STRATEGIES[3])
        sh_bc = compute_shapley_attribution(STRATEGIES[1], STRATEGIES[2])
        self.assertAlmostEqual(sum(sh_ad.contributions_pp.values()), sh_ad.total_delta_pp, places=10)
        self.assertAlmostEqual(sum(sh_bc.contributions_pp.values()), sh_bc.total_delta_pp, places=10)
        # In B -> C, forced eviction o is the largest VRAM-layer lever (larger than b and k)
        self.assertGreater(sh_bc.contributions_pp["o"], sh_bc.contributions_pp["k"])
        self.assertGreater(sh_bc.contributions_pp["o"], sh_bc.contributions_pp["b"])

    def test_electricity_equation_exactness(self) -> None:
        # Verify E = 30 * H * P * [rho * r_off + (1 - rho) * r_peak]
        cfg = STRATEGIES[3]
        cost = CostParameters()
        res = simulate_vram_schedule(cfg, cost)
        expected_e = 30.0 * 18.0 * 0.30 * (0.75 * 2.00 + 0.25 * 5.80)
        self.assertAlmostEqual(res.monthly_elec_cost_twd, expected_e, places=10)

    def test_valuation_scaling_preserves_relative_speedup(self) -> None:
        rows = run_valuation_scaling((120.0, 20.0, 10.0))
        for r in rows:
            self.assertGreater(r["relative_speedup_ratio"], 5.8)
            self.assertLess(r["relative_speedup_ratio"], 6.1)

    def test_off_peak_cost_only_lever(self) -> None:
        iso = run_off_peak_isolation()
        self.assertEqual(iso["utilization_delta_pp"], 0.0)
        self.assertAlmostEqual(iso["monthly_elec_saved_twd"], 400.14)
        self.assertAlmostEqual(iso["elec_reduction_pct"], 45.6)

    def test_svg_chart_generation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p1, p2 = write_all_svg_charts(Path(tmp))
            self.assertTrue(p1.exists() and p1.stat().st_size > 2000)
            self.assertTrue(p2.exists() and p2.stat().st_size > 2000)
            self.assertIn("<svg", p1.read_text(encoding="utf-8"))
            self.assertIn("<svg", p2.read_text(encoding="utf-8"))

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            simulate_vram_schedule(
                ScheduleConfig("X", "bad", 0.0, 1, 3.0, 8.0, 1.0, 0.0, 0.5)
            )
        with self.assertRaises(ValueError):
            simulate_vram_schedule(
                ScheduleConfig("X", "bad", 8.0, 0, 3.0, 8.0, 1.0, 0.0, 0.5)
            )
        with self.assertRaises(ValueError):
            simulate_vram_schedule(
                ScheduleConfig("X", "bad", 8.0, 1, 3.0, 8.0, 0.9, 0.0, 0.5)
            )
        with self.assertRaises(ValueError):
            simulate_vram_schedule(
                ScheduleConfig("X", "bad", 8.0, 1, 3.0, 8.0, 1.0, 1.0, 0.5)
            )


if __name__ == "__main__":
    unittest.main()
