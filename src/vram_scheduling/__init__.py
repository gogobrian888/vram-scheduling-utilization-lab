"""Public API for vram-scheduling-utilization-lab (SW-04)."""

from .model import (
    DEFAULT_COST_PARAMS,
    STRATEGIES,
    BATCH_SWEEP_GRID,
    OOM_ISOLATION_GRID,
    KV_ISOLATION_GRID,
    CostParameters,
    ScheduleConfig,
    SimulationResult,
    ShapleyAttribution,
    simulate_vram_schedule,
    run_strategy_comparison,
    run_batch_sensitivity,
    run_oom_isolation,
    run_kv_isolation,
    compute_shapley_attribution,
    run_valuation_scaling,
    run_off_peak_isolation,
    run_all_audits,
    run_full_report,
)

__version__ = "1.0.0"
SOFTWARE_DOI = "10.5281/zenodo.25710523"
PAPER_DOI = "10.5281/zenodo.25710521"
COMPANION_ROI_PAPER_DOI = "10.5281/zenodo.25708385"
COMPANION_ROI_SOFTWARE_DOI = "10.5281/zenodo.25708387"

__all__ = [
    "__version__",
    "SOFTWARE_DOI",
    "PAPER_DOI",
    "COMPANION_ROI_PAPER_DOI",
    "COMPANION_ROI_SOFTWARE_DOI",
    "DEFAULT_COST_PARAMS",
    "STRATEGIES",
    "BATCH_SWEEP_GRID",
    "OOM_ISOLATION_GRID",
    "KV_ISOLATION_GRID",
    "CostParameters",
    "ScheduleConfig",
    "SimulationResult",
    "ShapleyAttribution",
    "simulate_vram_schedule",
    "run_strategy_comparison",
    "run_batch_sensitivity",
    "run_oom_isolation",
    "run_kv_isolation",
    "compute_shapley_attribution",
    "run_valuation_scaling",
    "run_off_peak_isolation",
    "run_all_audits",
    "run_full_report",
]
