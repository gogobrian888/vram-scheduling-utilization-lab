# vram-scheduling-utilization-lab

[![Software DOI](https://img.shields.io/badge/Zenodo%20Software%20DOI-10.5281%2Fzenodo.25710523-blue)](https://doi.org/10.5281/zenodo.25710523)
[![Preprint DOI](https://img.shields.io/badge/Companion%20Preprint%20DOI-10.5281%2Fzenodo.25710521-green)](https://doi.org/10.5281/zenodo.25710521)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python >= 3.10](https://img.shields.io/badge/Python-%E2%89%A53.10-3776AB)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/Core%20Dependencies-Zero%20(stdlib%20only)-brightgreen)](src/vram_scheduling/model.py)

**Zero-dependency pure-Python simulation engine, publication-grade English SVG chart generator, and standalone offline HTML5 interactive simulator for dual-machine local AI VRAM scheduling, homogeneous batching overhead, forced eviction, KV-cache swap slowdown, and exact Shapley utilization attribution (SW-04, v1.0.0).**

> **Research-Nature Disclosure:** This toolkit implements a parameterized scenario simulation with order-of-magnitude settings representative of typical dual-machine on-premises AI hardware and software. It is not calibrated against real production telemetry logs. Monetary fields use illustrative valuations (`NT$10,000/month` capex amortization over `NT$360,000` / 36 months; `NT$120/task` substitute valuation) and support relative cross-strategy comparisons rather than absolute payback forecasts.

---

## Companion Publications

- **Companion Zenodo Preprint (This Study):** *Where Does Local AI Utilization Leak? A Parameterized Simulation of VRAM Batching and Changeover Overhead in Dual-Machine On-Premises Systems* — Cheng-An Chen (ORCID: [0009-0001-7776-8742](https://orcid.org/0009-0001-7776-8742)), [https://doi.org/10.5281/zenodo.25710521](https://doi.org/10.5281/zenodo.25710521)
- **GitHub Repository:** [https://github.com/gogobrian888/vram-scheduling-utilization-lab](https://github.com/gogobrian888/vram-scheduling-utilization-lab)
- **Zenodo Software Archive (SW-04):** `vram-scheduling-utilization-lab v1.0.0`, [https://doi.org/10.5281/zenodo.25710523](https://doi.org/10.5281/zenodo.25710523)
- **Preceding Study in Series (ROI Break-Even):** *Can Buying High-End Hardware for Local AI Ever Pay for Itself? A Dual-Machine ROI Break-Even Simulation Calibrated on Real Market Prices and Labor Rates* — [https://doi.org/10.5281/zenodo.25708385](https://doi.org/10.5281/zenodo.25708385) (Companion Software SW-03: [https://doi.org/10.5281/zenodo.25708387](https://doi.org/10.5281/zenodo.25708387))

---

## Repository Structure

```text
vram-scheduling-utilization-lab/
├── CITATION.cff                          # Machine-readable citation metadata
├── LICENSE                               # MIT License
├── pyproject.toml                        # Python packaging metadata (zero runtime dependencies)
├── README.md                             # Documentation & quick-start guide
├── assets/
│   ├── fig1_batching_overhead_EN.svg     # Figure 1: Batch size vs. changeover overhead & utilization
│   ├── fig1_batching_overhead_EN.png     # High-DPI raster export of Figure 1
│   ├── fig2_strategy_attribution_EN.svg  # Figure 2: Window efficiency & exact Shapley attribution
│   └── fig2_strategy_attribution_EN.png  # High-DPI raster export of Figure 2
├── src/vram_scheduling/
│   ├── __init__.py                       # Public API & DOI constants
│   ├── model.py                          # Closed-form engine, Tables 1-5, Shapley attribution & 10 audits
│   ├── charts.py                         # Pure-Python publication-grade English SVG generator
│   └── cli.py                            # CLI: run / audit / plot / export
├── tests/
│   └── test_model.py                     # Deterministic verification suite (unittest & pytest)
└── web/
    └── index.html                        # Standalone offline English interactive simulator
```

---

## Closed-Form Model & Multiplicative Factorization

Given daily scheduling window $H \in (0, 24]$ (h), homogeneous batch size $b \ge 1$, per-switch changeover time $s$ (min), pure inference time $\tau$ (min), KV-cache swap slowdown multiplier $k \ge 1$, OOM interruption loss fraction $o \in [0, 1)$, and off-peak operating share $\rho \in [0, 1]$:

$$
T = \tau k + \frac{s}{b}, \qquad U = 60 H (1 - o), \qquad N = \frac{U}{T}, \qquad N_{30} = 30 N
$$

$$
\eta = 100 \cdot \frac{N \tau / 60}{24} = 100 \cdot \left(\frac{H}{24}\right) \cdot (1 - o) \cdot \frac{1}{k + \frac{s}{b\tau}}, \qquad \eta_{\mathrm{win}} = \frac{\eta}{H/24} = 100 \cdot \frac{1 - o}{k + \frac{s}{b\tau}}
$$

$$
\phi = 100 \cdot \frac{s / b}{T}, \qquad E = 30 H \cdot P \cdot \left[\rho\, r_{\mathrm{off}} + (1 - \rho)\, r_{\mathrm{peak}}\right]
$$

$$
C = \frac{K_{\mathrm{mo}} + E}{N_{30}}, \qquad B = \frac{K_{\mathrm{tot}}}{v N_{30} - E} \quad (v N_{30} > E)
$$

---

## Quick Start

No external Python packages are required (standard library only, Python $\ge 3.10$).

```bash
# 1. Run full deterministic unit & audit suite (zero installs required)
PYTHONPATH=src python3 -m unittest discover -s tests -v

# 2. Run all tables and 10 audit assertions from CLI
PYTHONPATH=src python3 -m vram_scheduling.cli run

# 3. Run only the 10-point deterministic audit
PYTHONPATH=src python3 -m vram_scheduling.cli audit

# 4. Generate publication-grade English SVG figures
PYTHONPATH=src python3 -m vram_scheduling.cli plot --output-dir assets

# 5. Export machine-readable JSON & Markdown reports
PYTHONPATH=src python3 -m vram_scheduling.cli export --json results.json --md results.md
```

Or install in editable mode (`pip install --no-build-isolation -e .`) and invoke `vram-sched run`.

Open [`web/index.html`](web/index.html) directly in any browser (no server or internet required) to explore custom schedules interactively.

---

## Verification Summary (10/10 Deterministic Checks PASS)

| # | Verification Check | Result |
|---:|---|---|
| 1 | All baseline strategy outputs finite and complete | PASS (4/4 strategies) |
| 2 | Strategy A $\to$ D effective utilization strictly increases | PASS (`12.32% < 27.03% < 56.89% < 71.71%`) |
| 3 | Batch sweep changeover overhead strictly decreases | PASS (`27.27% -> 1.84%`) |
| 4 | Batch sweep unit task cost strictly decreases | PASS (`NT$3.63 -> NT$2.69`) |
| 5 | OOM isolation utilization strictly decreases | PASS (`58.07% -> 44.44%`, `-13.63 pp`) |
| 6 | KV-cache isolation utilization strictly decreases | PASS (`59.53% -> 44.91%`, `-14.62 pp`) |
| 7 | Closed-form multiplicative factorization identity exactness | PASS (max error $< 10^{-12}$) |
| 8 | Hand-computation cross-check (Strategy A & Batch $b=1$) | PASS (exact match) |
| 9 | Exact Shapley efficiency conservation ($A\to D$ and $B\to C$) | PASS (error $< 10^{-12}$) |
| 10 | Off-peak tariff invariance of utilization (cost-only lever) | PASS ($\Delta\eta = 0.00\text{ pp}$, saves `NT$400.14/mo`) |
