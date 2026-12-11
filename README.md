# Scientific Discovery Funnel (`v1.1.0`)

<p align="center">
  <img src="assets/social_preview.png" alt="Scientific Discovery Funnel v1.1.0" width="100%">
</p>

**5-Stage Zero-GPU (`0.00 CU`) Pre-Registration, Falsification & Wedge-Mining Funnel for Scientific Discovery (`F0 → F4`)**  
**面向跨学科科研选题、机器学习架构设计与空间因果识别的五阶段零算力证伪与高价值切口挖掘漏斗**

[![License: MIT](https://img.shields.io/badge/License-MIT-005C47.svg)](LICENSE)
[![Version](https://img.shields.io/badge/Version-v1.1.0-FD550A.svg)](SKILL.md)
[![Zero External APIs](https://img.shields.io/badge/Runtime-Pure%20Python%20Stdlib-1E293B.svg)](scripts/funnel_cli.py)

---

## Why `scientific-discovery-funnel`?

Most failed research projects waste weeks of paid GPU compute or econometric engineering on hypotheses that either:
1. Collide directly with recent preprints or adjacent-community aliases (**`F0` Prior-Art Collision**);
2. Attack a benchmark where the best fixed universal baseline already leaves `< 5%` oracle regret or where irreducible same-coordinate noise dominates (**`F1` Zero-Headroom Trap**);
3. Appear to beat baselines only because of subtle test-fold label leakage or spatial/temporal autocorrelation (**`F2` Leakage Illusion**); or
4. Rely on incremental hyperparameter tweaks rather than falsifiable mechanistic premises (**`F3` Incremental Baseline Trap**).

`scientific-discovery-funnel` enforces a deterministic, **`0.00-CU` pure-Python CPU pre-registration funnel** before committing full-scale compute—and automatically scans secondary metrics and outlier strata to mine **`PIVOT` wedges** whenever a naive primary hypothesis fails a gate.

---

## Five-Stage Funnel Architecture (`F0 → F4`)

| Stage | CLI Subcommand | Core Verification Gate | Automated Output |
| :--- | :--- | :--- | :--- |
| **`F0` · Prior-Art & Scoop Audit** | `verify-dois` · `f0-scoop-delta` | Live Crossref/DataCite HTTP-200 DOI check + 4-axis (`problem`, `mechanism`, `insight`, `domain`) 10-month signature & 48-month cross-community alias collision scoring | `f0_prior_art_verified.json` · `scoop_audit.json` |
| **`F1` · Zero-Training Headroom** | `f1-regret` · `f1-ceiling` | Track A (`ml-routing`): best-fixed universal regret `>= 5.0%` + automated high-regret `PIVOT` wedge scan; Track B (`mechanism-econometrics`): nested multi-grain within-group $R^2$ variance ceiling | `f1_headroom_and_ceiling.json` |
| **`F2` · CPU Pilot & Anti-Leakage** | `f2-leakage-audit` | True outer-cluster paired percentile bootstrap `95% CI` vs. `best_fixed` & `equal_weight` + **0-drift test-label-flip invariance** + pre-intervention falsification placebos | `f2_pilot_and_leakage_audit.json` |
| **`F3` · Mechanism & Kill-Shot** | `f3-mechanism-audit` | Observation-model premise check, naive-baseline classification (`NO-GO_INCREMENTAL` guard), intermediate-to-downstream falsification design & Reviewer Kill-Shot table | `mechanism_audit.json` · `DISCOVERY_FUNNEL_BLUEPRINT.md` |
| **`F4` · Human Verdict Gate** | `f4-verdict` | Deterministic synthesis into `GO` / `PIVOT` / `NO-GO` options—pausing strictly for human decision before full-scale compute | `funnel_verdict.json` |

---

## Installation & Quick Start

### 1. Install as an Agent Skill (Claude Code / Codex / Gemini / Cursor)
Clone directly into your global or workspace skills directory:
```bash
git clone https://github.com/chengqing198-lang/scientific-discovery-funnel.git ~/.agents/skills/scientific-discovery-funnel
```

### 2. Run the Standalone Pure-Python CLI
```bash
# Run the full offline self-test suite
python -B scripts/test_funnel_cli.py

# Initialize a new discovery funnel workspace
python -B scripts/funnel_cli.py init   --project-dir ./10_discovery_funnel   --title "Adaptive Multi-Scale Routing & Spatial Extrapolation"   --mode hybrid   --regret-threshold-pct 5.0   --ci-level 0.95   --output ./10_discovery_funnel/funnel_config.json
```

---

## Companion Open-Source Scientific Stack

- **[`research-guardrails`](https://github.com/chengqing198-lang/research-guardrails)** (`v1.3.0`) — 10-subcommand pre-submission quality gates (`fig-audit`, `leakage`, `causal-hygiene`, `claim-code`, `page-audit`, `review-ui`).
- **[`research-narrative-studio`](https://github.com/chengqing198-lang/research-narrative-studio)** (`v2.1.0`) — Open-peer-review distilled cross-disciplinary framing routes (`Nature` / `Science` / `PNAS` / `ACL`).
- **[`paper-ai-detector`](https://github.com/chengqing198-lang/paper-ai-detector)** (`v2.2.0`) & **[`academic-prose-deai`](https://github.com/chengqing198-lang/academic-prose-deai)** (`v2.3.0`) — `HoloCadence-1D` bilingual structural AI-risk detection & `Gate-0` surgical prose repair.

---

## Citation & License

Released under the [MIT License](LICENSE). See [`CITATION.cff`](CITATION.cff) for BibTeX / APA metadata (`ORCID: 0009-0005-4884-3861`).
