"""Closed-form VRAM scheduling, batching, and utilization simulation engine.

Research-Nature Disclosure:
    Parameterized scenario simulation with order-of-magnitude settings for
    typical dual-machine local AI hardware and software; uncalibrated against
    empirical production logs. Monetary fields use illustrative valuations and
    support relative cross-strategy comparisons rather than absolute payback
    forecasts.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import itertools
import math
from typing import Dict, Iterable, List, Mapping, Sequence, Tuple


@dataclass(frozen=True)
class CostParameters:
    """Illustrative operating-cost and valuation parameters (TWD)."""

    power_kw: float = 0.30
    peak_elec_rate: float = 5.80
    off_peak_elec_rate: float = 2.00
    monthly_fixed_capex: float = 10_000.0
    total_hardware_capex: float = 360_000.0
    value_per_task: float = 120.0

    def validate(self) -> None:
        if self.power_kw < 0:
            raise ValueError("power_kw must be non-negative.")
        if self.peak_elec_rate < 0 or self.off_peak_elec_rate < 0:
            raise ValueError("Electricity rates must be non-negative.")
        if self.monthly_fixed_capex < 0 or self.total_hardware_capex <= 0:
            raise ValueError("Capex parameters must be valid positive/non-negative numbers.")
        if self.value_per_task < 0:
            raise ValueError("value_per_task must be non-negative.")


@dataclass(frozen=True)
class ScheduleConfig:
    """VRAM scheduling configuration for a single scenario."""

    strategy_id: str
    strategy_name: str
    daily_scheduled_hours: float  # H (hours/day, 0 < H <= 24)
    batch_size: int  # b (tasks per model changeover, b >= 1)
    swap_minutes_per_switch: float  # s (minutes per model load + eviction verification)
    base_task_minutes: float  # tau (pure inference minutes per standardized task)
    kv_swap_penalty: float  # k (KV-cache slowdown multiplier, k >= 1.0)
    oom_failure_rate: float  # o (OOM interruption loss fraction, 0 <= o < 1)
    off_peak_ratio: float  # rho (off-peak operating share, 0 <= rho <= 1)

    def validate(self) -> None:
        if not (0.0 < self.daily_scheduled_hours <= 24.0):
            raise ValueError("daily_scheduled_hours (H) must be in (0, 24].")
        if self.batch_size < 1:
            raise ValueError("batch_size (b) must be >= 1.")
        if self.swap_minutes_per_switch < 0:
            raise ValueError("swap_minutes_per_switch (s) must be >= 0.")
        if self.base_task_minutes <= 0:
            raise ValueError("base_task_minutes (tau) must be > 0.")
        if self.kv_swap_penalty < 1.0:
            raise ValueError("kv_swap_penalty (k) must be >= 1.0.")
        if not (0.0 <= self.oom_failure_rate < 1.0):
            raise ValueError("oom_failure_rate (o) must be in [0, 1).")
        if not (0.0 <= self.off_peak_ratio <= 1.0):
            raise ValueError("off_peak_ratio (rho) must be in [0, 1].")


@dataclass(frozen=True)
class SimulationResult:
    """Full exact and display-rounded simulation metrics for one schedule."""

    strategy_id: str
    strategy_name: str
    daily_scheduled_hours: float
    batch_size: int
    swap_minutes_per_switch: float
    base_task_minutes: float
    kv_swap_penalty: float
    oom_failure_rate: float
    off_peak_ratio: float
    # Intermediate & core physical metrics
    amortized_swap_minutes: float
    total_minutes_per_task: float
    usable_daily_minutes: float
    daily_tasks: float
    monthly_tasks: float
    pure_compute_hours_per_day: float
    effective_utilization_pct: float
    within_window_efficiency_pct: float
    changeover_overhead_pct: float
    # Financial metrics (illustrative TWD)
    avg_elec_rate_twd: float
    monthly_elec_cost_twd: float
    monthly_total_cost_twd: float
    elec_cost_share_pct: float
    unit_task_cost_twd: float
    monthly_net_benefit_twd: float
    break_even_months: float

    def to_summary_dict(self) -> Dict[str, object]:
        return {
            "strategy_id": self.strategy_id,
            "strategy_name": self.strategy_name,
            "H": self.daily_scheduled_hours,
            "b": self.batch_size,
            "s": self.swap_minutes_per_switch,
            "tau": self.base_task_minutes,
            "k": self.kv_swap_penalty,
            "o": self.oom_failure_rate,
            "rho": self.off_peak_ratio,
            "changeover_overhead_pct": round(self.changeover_overhead_pct, 2),
            "effective_utilization_pct": round(self.effective_utilization_pct, 2),
            "within_window_efficiency_pct": round(self.within_window_efficiency_pct, 2),
            "monthly_tasks": round(self.monthly_tasks, 1),
            "monthly_elec_cost_twd": round(self.monthly_elec_cost_twd, 2),
            "elec_cost_share_pct": round(self.elec_cost_share_pct, 2),
            "unit_task_cost_twd": round(self.unit_task_cost_twd, 2),
            "break_even_months": round(self.break_even_months, 2)
            if math.isfinite(self.break_even_months)
            else None,
        }


@dataclass(frozen=True)
class ShapleyAttribution:
    """Exact Shapley attribution of utilization gain between two configurations."""

    transition: str
    start_utilization_pct: float
    end_utilization_pct: float
    total_delta_pp: float
    contributions_pp: Dict[str, float]
    contributions_share_pct: Dict[str, float]

    def to_dict(self) -> Dict[str, object]:
        return {
            "transition": self.transition,
            "start_utilization_pct": round(self.start_utilization_pct, 2),
            "end_utilization_pct": round(self.end_utilization_pct, 2),
            "total_delta_pp": round(self.total_delta_pp, 2),
            "contributions_pp": {k: round(v, 2) for k, v in self.contributions_pp.items()},
            "contributions_share_pct": {
                k: round(v, 1) for k, v in self.contributions_share_pct.items()
            },
        }


DEFAULT_COST_PARAMS = CostParameters()

STRATEGIES: Tuple[ScheduleConfig, ...] = (
    ScheduleConfig(
        strategy_id="A",
        strategy_name="A: Single-item alternating changeover (no buffer)",
        daily_scheduled_hours=6.0,
        batch_size=1,
        swap_minutes_per_switch=3.0,
        base_task_minutes=8.0,
        kv_swap_penalty=1.35,
        oom_failure_rate=0.15,
        off_peak_ratio=0.10,
    ),
    ScheduleConfig(
        strategy_id="B",
        strategy_name="B: Nightly queue (no forced eviction)",
        daily_scheduled_hours=12.0,
        batch_size=2,
        swap_minutes_per_switch=3.0,
        base_task_minutes=8.0,
        kv_swap_penalty=1.20,
        oom_failure_rate=0.25,
        off_peak_ratio=0.50,
    ),
    ScheduleConfig(
        strategy_id="C",
        strategy_name="C: Forced eviction (small-batch aggregation)",
        daily_scheduled_hours=16.0,
        batch_size=5,
        swap_minutes_per_switch=3.0,
        base_task_minutes=8.0,
        kv_swap_penalty=1.05,
        oom_failure_rate=0.04,
        off_peak_ratio=0.65,
    ),
    ScheduleConfig(
        strategy_id="D",
        strategy_name="D: Homogeneous large batch + forced eviction + off-peak",
        daily_scheduled_hours=18.0,
        batch_size=15,
        swap_minutes_per_switch=3.0,
        base_task_minutes=8.0,
        kv_swap_penalty=1.00,
        oom_failure_rate=0.02,
        off_peak_ratio=0.75,
    ),
)

BATCH_SWEEP_GRID: Tuple[int, ...] = (1, 2, 3, 5, 8, 10, 15, 20)
OOM_ISOLATION_GRID: Tuple[float, ...] = (0.02, 0.04, 0.15, 0.25)
KV_ISOLATION_GRID: Tuple[float, ...] = (1.00, 1.05, 1.20, 1.35)


def simulate_vram_schedule(
    config: ScheduleConfig,
    cost: CostParameters = DEFAULT_COST_PARAMS,
) -> SimulationResult:
    """Evaluate the closed-form VRAM scheduling and utilization model.

    Exact closed-form identities:
        T       = tau * k + s / b
        U       = 60 * H * (1 - o)
        N       = U / T,   N_30 = 30 * N
        eta     = 100 * (N * tau / 60) / 24
                = 100 * (H / 24) * (1 - o) / (k + s / (b * tau))
        eta_win = eta / (H / 24) = 100 * (1 - o) / (k + s / (b * tau))
        phi     = 100 * (s / b) / T
        E       = 30 * H * P * [rho * r_off + (1 - rho) * r_peak]
        C       = (K_mo + E) / N_30
        B       = K_tot / (v * N_30 - E)   if v * N_30 > E else inf
    """
    config.validate()
    cost.validate()

    eff_task_minutes = config.base_task_minutes * config.kv_swap_penalty
    amortized_swap_minutes = config.swap_minutes_per_switch / config.batch_size
    total_minutes_per_task = eff_task_minutes + amortized_swap_minutes

    usable_daily_minutes = config.daily_scheduled_hours * 60.0 * (1.0 - config.oom_failure_rate)
    daily_tasks = usable_daily_minutes / total_minutes_per_task
    monthly_tasks = daily_tasks * 30.0

    pure_compute_hours_per_day = (daily_tasks * config.base_task_minutes) / 60.0
    effective_utilization_pct = (pure_compute_hours_per_day / 24.0) * 100.0
    within_window_efficiency_pct = (
        pure_compute_hours_per_day / config.daily_scheduled_hours
    ) * 100.0
    changeover_overhead_pct = (amortized_swap_minutes / total_minutes_per_task) * 100.0

    avg_elec_rate_twd = (
        config.off_peak_ratio * cost.off_peak_elec_rate
        + (1.0 - config.off_peak_ratio) * cost.peak_elec_rate
    )
    monthly_elec_cost_twd = (
        config.daily_scheduled_hours * 30.0 * cost.power_kw * avg_elec_rate_twd
    )
    monthly_total_cost_twd = cost.monthly_fixed_capex + monthly_elec_cost_twd
    elec_cost_share_pct = (
        (monthly_elec_cost_twd / monthly_total_cost_twd) * 100.0
        if monthly_total_cost_twd > 0
        else 0.0
    )
    unit_task_cost_twd = (
        monthly_total_cost_twd / monthly_tasks if monthly_tasks > 0 else math.inf
    )

    monthly_net_benefit_twd = (monthly_tasks * cost.value_per_task) - monthly_elec_cost_twd
    break_even_months = (
        cost.total_hardware_capex / monthly_net_benefit_twd
        if monthly_net_benefit_twd > 0
        else math.inf
    )

    return SimulationResult(
        strategy_id=config.strategy_id,
        strategy_name=config.strategy_name,
        daily_scheduled_hours=config.daily_scheduled_hours,
        batch_size=config.batch_size,
        swap_minutes_per_switch=config.swap_minutes_per_switch,
        base_task_minutes=config.base_task_minutes,
        kv_swap_penalty=config.kv_swap_penalty,
        oom_failure_rate=config.oom_failure_rate,
        off_peak_ratio=config.off_peak_ratio,
        amortized_swap_minutes=amortized_swap_minutes,
        total_minutes_per_task=total_minutes_per_task,
        usable_daily_minutes=usable_daily_minutes,
        daily_tasks=daily_tasks,
        monthly_tasks=monthly_tasks,
        pure_compute_hours_per_day=pure_compute_hours_per_day,
        effective_utilization_pct=effective_utilization_pct,
        within_window_efficiency_pct=within_window_efficiency_pct,
        changeover_overhead_pct=changeover_overhead_pct,
        avg_elec_rate_twd=avg_elec_rate_twd,
        monthly_elec_cost_twd=monthly_elec_cost_twd,
        monthly_total_cost_twd=monthly_total_cost_twd,
        elec_cost_share_pct=elec_cost_share_pct,
        unit_task_cost_twd=unit_task_cost_twd,
        monthly_net_benefit_twd=monthly_net_benefit_twd,
        break_even_months=break_even_months,
    )


def run_strategy_comparison(
    strategies: Sequence[ScheduleConfig] = STRATEGIES,
    cost: CostParameters = DEFAULT_COST_PARAMS,
) -> List[SimulationResult]:
    """Table 1: Evaluate the four baseline VRAM scheduling strategies (A-D)."""
    return [simulate_vram_schedule(cfg, cost) for cfg in strategies]


def run_batch_sensitivity(
    batch_grid: Iterable[int] = BATCH_SWEEP_GRID,
    cost: CostParameters = DEFAULT_COST_PARAMS,
) -> List[SimulationResult]:
    """Table 2: Sweep homogeneous batch size b holding H=18, k=1.00, o=0.02, rho=0.75."""
    rows: List[SimulationResult] = []
    for b in batch_grid:
        cfg = ScheduleConfig(
            strategy_id=f"B{b}",
            strategy_name=f"Batch_{b}",
            daily_scheduled_hours=18.0,
            batch_size=b,
            swap_minutes_per_switch=3.0,
            base_task_minutes=8.0,
            kv_swap_penalty=1.00,
            oom_failure_rate=0.02,
            off_peak_ratio=0.75,
        )
        rows.append(simulate_vram_schedule(cfg, cost))
    return rows


def run_oom_isolation(
    oom_grid: Iterable[float] = OOM_ISOLATION_GRID,
    cost: CostParameters = DEFAULT_COST_PARAMS,
) -> List[SimulationResult]:
    """Table 3: Isolate OOM failure rate o holding H=16, b=5, k=1.05, rho=0.65."""
    rows: List[SimulationResult] = []
    for oom in oom_grid:
        cfg = ScheduleConfig(
            strategy_id=f"OOM_{oom:.2f}",
            strategy_name=f"OOM_{oom:.2f}",
            daily_scheduled_hours=16.0,
            batch_size=5,
            swap_minutes_per_switch=3.0,
            base_task_minutes=8.0,
            kv_swap_penalty=1.05,
            oom_failure_rate=oom,
            off_peak_ratio=0.65,
        )
        rows.append(simulate_vram_schedule(cfg, cost))
    return rows


def run_kv_isolation(
    kv_grid: Iterable[float] = KV_ISOLATION_GRID,
    cost: CostParameters = DEFAULT_COST_PARAMS,
) -> List[SimulationResult]:
    """Table 4: Isolate KV-cache slowdown k holding H=16, b=5, o=0.04, rho=0.65."""
    rows: List[SimulationResult] = []
    for kv in kv_grid:
        cfg = ScheduleConfig(
            strategy_id=f"KV_{kv:.2f}",
            strategy_name=f"KV_{kv:.2f}",
            daily_scheduled_hours=16.0,
            batch_size=5,
            swap_minutes_per_switch=3.0,
            base_task_minutes=8.0,
            kv_swap_penalty=kv,
            oom_failure_rate=0.04,
            off_peak_ratio=0.65,
        )
        rows.append(simulate_vram_schedule(cfg, cost))
    return rows


def compute_shapley_attribution(
    start: ScheduleConfig,
    end: ScheduleConfig,
    cost: CostParameters = DEFAULT_COST_PARAMS,
    transition_label: str | None = None,
) -> ShapleyAttribution:
    """Compute exact 4-factor Shapley attribution of effective utilization delta.

    Evaluates all 4! = 24 permutations across the four utilization-bearing
    control levers:
        - H: daily_scheduled_hours (window expansion)
        - b: batch_size (homogeneous batch aggregation)
        - k: kv_swap_penalty (KV-cache safety buffer)
        - o: oom_failure_rate (forced VRAM eviction)
    """
    factor_fields = {
        "H": "daily_scheduled_hours",
        "b": "batch_size",
        "k": "kv_swap_penalty",
        "o": "oom_failure_rate",
    }
    factors = tuple(factor_fields.keys())
    accum = {f: 0.0 for f in factors}

    base_start = asdict(start)
    base_end = asdict(end)

    start_eta = simulate_vram_schedule(start, cost).effective_utilization_pct
    end_eta = simulate_vram_schedule(end, cost).effective_utilization_pct
    total_delta = end_eta - start_eta

    for perm in itertools.permutations(factors):
        cur = dict(base_start)
        cur_eta = start_eta
        for f in perm:
            field = factor_fields[f]
            cur[field] = base_end[field]
            new_eta = simulate_vram_schedule(ScheduleConfig(**cur), cost).effective_utilization_pct
            accum[f] += new_eta - cur_eta
            cur_eta = new_eta

    n_perm = math.factorial(len(factors))
    contrib_pp = {f: accum[f] / n_perm for f in factors}
    contrib_share = {
        f: (contrib_pp[f] / total_delta * 100.0 if abs(total_delta) > 1e-12 else 0.0)
        for f in factors
    }

    return ShapleyAttribution(
        transition=transition_label or f"{start.strategy_id} -> {end.strategy_id}",
        start_utilization_pct=start_eta,
        end_utilization_pct=end_eta,
        total_delta_pp=total_delta,
        contributions_pp=contrib_pp,
        contributions_share_pct=contrib_share,
    )


def run_valuation_scaling(
    valuations_twd: Sequence[float] = (120.0, 20.0, 10.0),
) -> List[Dict[str, float]]:
    """Evaluate relative Strategy A vs. D break-even stability across task valuations."""
    strat_a, strat_d = STRATEGIES[0], STRATEGIES[3]
    rows: List[Dict[str, float]] = []
    for val in valuations_twd:
        cost = CostParameters(value_per_task=val)
        res_a = simulate_vram_schedule(strat_a, cost)
        res_d = simulate_vram_schedule(strat_d, cost)
        rows.append(
            {
                "value_per_task_twd": val,
                "break_even_A_months": round(res_a.break_even_months, 2),
                "break_even_D_months": round(res_d.break_even_months, 2),
                "relative_speedup_ratio": round(
                    res_a.break_even_months / res_d.break_even_months, 2
                ),
            }
        )
    return rows


def run_off_peak_isolation(
    cost: CostParameters = DEFAULT_COST_PARAMS,
) -> Dict[str, float]:
    """Isolate off-peak tariff locking (rho=0.10 -> 0.75) at Strategy D's baseline."""
    strat_d = STRATEGIES[3]
    d_peak = ScheduleConfig(**{**asdict(strat_d), "off_peak_ratio": 0.10})
    r_peak = simulate_vram_schedule(d_peak, cost)
    r_off = simulate_vram_schedule(strat_d, cost)
    saved = r_peak.monthly_elec_cost_twd - r_off.monthly_elec_cost_twd
    return {
        "peak_elec_twd": round(r_peak.monthly_elec_cost_twd, 2),
        "off_peak_elec_twd": round(r_off.monthly_elec_cost_twd, 2),
        "monthly_elec_saved_twd": round(saved, 2),
        "elec_reduction_pct": round((saved / r_peak.monthly_elec_cost_twd) * 100.0, 1),
        "unit_cost_peak_twd": round(r_peak.unit_task_cost_twd, 2),
        "unit_cost_off_peak_twd": round(r_off.unit_task_cost_twd, 2),
        "unit_cost_reduction_pct": round(
            (1.0 - r_off.unit_task_cost_twd / r_peak.unit_task_cost_twd) * 100.0, 1
        ),
        "utilization_delta_pp": round(
            r_off.effective_utilization_pct - r_peak.effective_utilization_pct, 6
        ),
    }


def run_all_audits(cost: CostParameters = DEFAULT_COST_PARAMS) -> List[Tuple[str, bool, str]]:
    """Execute 10 deterministic verification and mathematical-identity checks."""
    strat_res = run_strategy_comparison(STRATEGIES, cost)
    batch_res = run_batch_sensitivity(BATCH_SWEEP_GRID, cost)
    oom_res = run_oom_isolation(OOM_ISOLATION_GRID, cost)
    kv_res = run_kv_isolation(KV_ISOLATION_GRID, cost)
    sh_ad = compute_shapley_attribution(STRATEGIES[0], STRATEGIES[3], cost)
    sh_bc = compute_shapley_attribution(STRATEGIES[1], STRATEGIES[2], cost)
    off_iso = run_off_peak_isolation(cost)

    checks: List[Tuple[str, bool, str]] = []

    # 1. No missing or non-finite values across all baseline strategies
    c1 = all(
        math.isfinite(r.effective_utilization_pct)
        and math.isfinite(r.changeover_overhead_pct)
        and math.isfinite(r.unit_task_cost_twd)
        and math.isfinite(r.break_even_months)
        for r in strat_res
    )
    checks.append(("1. All strategy outputs finite and complete", c1, "4/4 strategies finite"))

    # 2. Strict monotonicity of effective utilization A < B < C < D
    etas = [r.effective_utilization_pct for r in strat_res]
    c2 = all(a < b for a, b in zip(etas, etas[1:]))
    checks.append(
        (
            "2. Strategy A->D effective utilization strictly increases",
            c2,
            " < ".join(f"{e:.2f}%" for e in etas),
        )
    )

    # 3. Strict monotonicity of changeover overhead decrease as b increases
    phis = [r.changeover_overhead_pct for r in batch_res]
    c3 = all(a > b for a, b in zip(phis, phis[1:]))
    checks.append(
        (
            "3. Batch sweep changeover overhead strictly decreases",
            c3,
            f"{phis[0]:.2f}% -> {phis[-1]:.2f}%",
        )
    )

    # 4. Strict monotonicity of unit task cost decrease as b increases
    costs = [r.unit_task_cost_twd for r in batch_res]
    c4 = all(a > b for a, b in zip(costs, costs[1:]))
    checks.append(
        (
            "4. Batch sweep unit task cost strictly decreases",
            c4,
            f"NT${costs[0]:.2f} -> NT${costs[-1]:.2f}",
        )
    )

    # 5. OOM isolation strict decrease
    oom_etas = [r.effective_utilization_pct for r in oom_res]
    c5 = all(a > b for a, b in zip(oom_etas, oom_etas[1:]))
    checks.append(
        (
            "5. OOM isolation utilization strictly decreases",
            c5,
            f"{oom_etas[0]:.2f}% -> {oom_etas[-1]:.2f}% (-{oom_etas[0]-oom_etas[-1]:.2f} pp)",
        )
    )

    # 6. KV-cache slowdown isolation strict decrease
    kv_etas = [r.effective_utilization_pct for r in kv_res]
    c6 = all(a > b for a, b in zip(kv_etas, kv_etas[1:]))
    checks.append(
        (
            "6. KV-cache isolation utilization strictly decreases",
            c6,
            f"{kv_etas[0]:.2f}% -> {kv_etas[-1]:.2f}% (-{kv_etas[0]-kv_etas[-1]:.2f} pp)",
        )
    )

    # 7. Closed-form multiplicative factorization identity exactness (<1e-12)
    max_err = 0.0
    for cfg, r in zip(STRATEGIES, strat_res):
        eta_cf = (
            100.0
            * (cfg.daily_scheduled_hours / 24.0)
            * (1.0 - cfg.oom_failure_rate)
            / (cfg.kv_swap_penalty + cfg.swap_minutes_per_switch / (cfg.batch_size * cfg.base_task_minutes))
        )
        max_err = max(max_err, abs(eta_cf - r.effective_utilization_pct))
    c7 = max_err < 1e-12
    checks.append(
        ("7. Multiplicative factorization identity exactness", c7, f"max error = {max_err:.2e}")
    )

    # 8. Hand-computation cross-check for Strategy A and Batch b=1
    a = strat_res[0]
    b1 = batch_res[0]
    c8 = (
        abs(a.total_minutes_per_task - 13.8) < 1e-12
        and abs(a.usable_daily_minutes - 306.0) < 1e-12
        and round(a.effective_utilization_pct, 2) == 12.32
        and round(a.changeover_overhead_pct, 2) == 21.74
        and round(b1.effective_utilization_pct, 2) == 53.45
        and round(b1.changeover_overhead_pct, 2) == 27.27
    )
    checks.append(
        (
            "8. Hand-computation cross-check (Strategy A & b=1)",
            c8,
            "Strategy A (12.32%, 21.74%) & b=1 (53.45%, 27.27%) exact",
        )
    )

    # 9. Exact Shapley efficiency axiom (sum of attributions == total delta)
    err_ad = abs(sum(sh_ad.contributions_pp.values()) - sh_ad.total_delta_pp)
    err_bc = abs(sum(sh_bc.contributions_pp.values()) - sh_bc.total_delta_pp)
    c9 = err_ad < 1e-12 and err_bc < 1e-12
    checks.append(
        (
            "9. Exact Shapley efficiency conservation (A->D, B->C)",
            c9,
            f"A->D err={err_ad:.2e}, B->C err={err_bc:.2e}",
        )
    )

    # 10. Off-peak tariff invariance of utilization (rho affects cost only)
    c10 = (
        abs(off_iso["utilization_delta_pp"]) < 1e-12
        and off_iso["monthly_elec_saved_twd"] > 0.0
    )
    checks.append(
        (
            "10. Off-peak tariff invariance of utilization (cost-only lever)",
            c10,
            f"delta eta=0.00 pp, elec saved=NT${off_iso['monthly_elec_saved_twd']:.2f}/mo",
        )
    )

    return checks


def run_full_report(cost: CostParameters = DEFAULT_COST_PARAMS) -> Dict[str, object]:
    """Assemble the complete JSON-serializable report for all tables and audits."""
    strat_res = run_strategy_comparison(STRATEGIES, cost)
    batch_res = run_batch_sensitivity(BATCH_SWEEP_GRID, cost)
    oom_res = run_oom_isolation(OOM_ISOLATION_GRID, cost)
    kv_res = run_kv_isolation(KV_ISOLATION_GRID, cost)
    sh_ad = compute_shapley_attribution(STRATEGIES[0], STRATEGIES[3], cost, "A -> D")
    sh_bc = compute_shapley_attribution(STRATEGIES[1], STRATEGIES[2], cost, "B -> C")
    audits = run_all_audits(cost)

    return {
        "cost_parameters": asdict(cost),
        "table1_strategies": [r.to_summary_dict() for r in strat_res],
        "table2_batch_sensitivity": [r.to_summary_dict() for r in batch_res],
        "table3_oom_isolation": [r.to_summary_dict() for r in oom_res],
        "table4_kv_isolation": [r.to_summary_dict() for r in kv_res],
        "table5_shapley_attribution": [sh_ad.to_dict(), sh_bc.to_dict()],
        "off_peak_isolation": run_off_peak_isolation(cost),
        "valuation_scaling": run_valuation_scaling(),
        "audits": [
            {"check": name, "passed": ok, "detail": detail} for name, ok, detail in audits
        ],
        "audits_passed": sum(1 for _, ok, _ in audits if ok),
        "audits_total": len(audits),
    }
