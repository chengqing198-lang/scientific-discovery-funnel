---
name: scientific-discovery-funnel
metadata:
  version: "1.1"
description: >-
  Run a 5-stage zero-GPU pre-registration and falsification funnel (F0 Prior-Art
  & Open-Data Collision, F1 Oracle Regret & Variance Ceiling, F2 Zero-CU CPU
  Pilot & Label-Flip Leakage Audit, F3 Mathematical Identification & Reviewer
  Defense, F4 GO/PIVOT/NO-GO Compute & Publication Blueprint) before launching
  any new research paper, ML/MoE/distillation architecture, spatial/causal
  econometric study, or heavy GPU sweep. Automatically mines high-regret or
  high-variance PIVOT wedges whenever a primary hypothesis fails a gate and
  presents GO/PIVOT/NO-GO options for human decision.
---

# Scientific Discovery Funnel v1.1 (`F0 -> F4`)

## Overview
Eliminates sunk GPU/engineering cost and novelty collisions by forcing every new research track or model architecture through a **5-stage, `0.00 CU` local CPU falsification & wedge-mining funnel** before full-scale execution. Supports three tracks (`ml-routing`, `mechanism-econometrics`, and `hybrid`) via a deterministic stdlib CLI ([funnel_cli.py](./scripts/funnel_cli.py)).

## Dependencies
Reuse these installed skills rather than reimplementing their capabilities:
- **`literature-search-openalex`**, **`literature-search-arxiv`**, **`literature-search-biorxiv`**, **`literature-search-europepmc`**, **`pubmed-database`**: Retrieve candidate prior-art papers & preprints across decomposed sub-domains (`Domain A / B / C`) in Stage `F0`.
- **`uv`**: Always invoke `funnel_cli.py` via `uv run python -B` (zero global environment mutation).
- **Independent Read-Only CLI Auditor**: Run Stage `F4` independent read-only double-blind funnel verification to guarantee zero upstream file mutation.
- **`journal-figure-craft`**: Render `159.20 mm` pure-vector funnel diagnostic candidates (`Variant A / B / C`) and present **all** variants to the user without machine aesthetic winner selection (`human-figure-selection`).
- **Compute Stop-Loss Guard**: Enforce strict `P90` wall-clock GPU budgeting and proactive stop-loss checks only after an explicit human `GO` decision.

## Quick Start
Always resolve `uv` (or use `uv` on `PATH`) and write outputs to files inside an isolated funnel folder:

```powershell
$UV = "uv" # or Winget uv.exe path
$CLI = "./scripts/funnel_cli.py"

& $UV run python -B $CLI init `
  --project-dir ".\10_discovery_funnel" `
  --title "Adaptive Multi-Scale Routing & Spatial Extrapolation" `
  --mode hybrid `
  --regret-threshold-pct 5.0 `
  --ci-level 0.95 `
  --output ".\10_discovery_funnel\funnel_config.json"
```

---

## 5-Stage Workflow Protocol

### Stage `F0` — Live Prior-Art Collision & Open-Data Audit
1. Decompose the proposed idea into 2–3 orthogonal sub-domains (`Domain A`: core mechanism/task, `Domain B`: modality/covariates, `Domain C`: architecture/identification).
2. Search 2022–present journals and preprints using `literature-search-openalex`, `literature-search-arxiv`, and `literature-search-biorxiv` to hunt for **near-duplicate benchmarks or methods** (not supportive citations!).
3. Audit candidate public datasets for exact license (`CC0` / `CC-BY` / `MIT`), spatial coordinate precision, temporal cadence, and **true independent outer units** (`N_regions` / `N_studies`, never inflated row/step counts).
4. Run `verify-dois` to confirm HTTP `200` registration and exact DOI identity across Crossref and DataCite (**any non-200 or mismatched DOI exits `1` and must be removed immediately**):
   ```powershell
   & $UV run python -B $CLI verify-dois `
     --input-json ".\10_discovery_funnel\f0_candidates.json" `
     --limit 50 `
     --output ".\10_discovery_funnel\f0_prior_art_verified.json"
   ```
5. **Checkpoint**: If `F0` exposes direct collision (`COLLISION_STOP` or `CONDITIONAL`), isolate the exact untested residual wedge and mine `PIVOT` options.

Search recent signature phrases over 10 months and adjacent communities' aliases over 48 months. Rotate broad-domain, method-signature, adjacent-problem and escape-mechanism queries. Keep dates, hits and full-text method locations with the search record. This audit scores supplied evidence. [Microsoft Scoop-Check](https://github.com/microsoft/ResearchStudio/tree/main/ResearchStudio-Idea/skills/scoop_check)

Run `f0-scoop-delta --input-json scoop.json --output scoop_audit.json [--strict]`. Supply research_problem, claimed_novelty, three signature_terms, two distinct community/term aliases in alias_terms, query_roles, prior_works and one_sentence_delta. Use the four keys in `discovery_audits.ROLES`. Each prior records id, title, year, evidence_level, four boolean axis_match values, what_they_did and what_step_was_missed. Count overlap on problem framing, core mechanism, key insight and application domain. Report the closest paper's level and inspect high-overlap abstract-only hits. State the specific construction or measurement behind the Unlike delta.

### Stage `F1` — Zero-Training Oracle Headroom & Variance Ceiling (`0.00 CU`)
Run the track-appropriate subcommand on existing benchmark outputs or raw covariates before writing new model training loops:

- **Track A (`ml-routing` / Ensemble / Architecture)**: Run `f1-regret`.
  - Default gate: Best universal fixed baseline's mean relative regret across outer units and primary metrics must be **`>= 5.0%`**.
  - If primary regret `< 5.0%` (`FAIL`), `f1-regret` **automatically scans all secondary/diagnostic metrics and outlier units** to surface high-regret **`PIVOT` wedges** (e.g., `2.45%` primary regret vs. `55.3%` `72h W1` radial-distribution regret).
  ```powershell
  & $UV run python -B $CLI f1-regret `
    --scores-csv ".\10_discovery_funnel\baseline_scores.csv" `
    --primary-metrics "nll_1step,es24_m,es72_m" `
    --diagnostic-metrics "w1_disp72_m,ud_tv" `
    --regret-threshold-pct 5.0 `
    --output ".\10_discovery_funnel\f1_headroom_and_ceiling.json"
  ```

- **Track B (`mechanism-econometrics` / Spatial Scaling)**: Run `f1-ceiling`.
  - Computes hierarchical within-group $R^2$ upper bounds across nested spatial/structural grains (e.g., `grid_1km -> grid_100m -> grid_10m -> exact_coord`), isolating the irreducible same-coordinate noise floor and between-study denominator/nuisance variance shares.
  ```powershell
  & $UV run python -B $CLI f1-ceiling `
    --data-csv ".\10_discovery_funnel\site_hierarchy.csv" `
    --group-col "study_id" `
    --hierarchy-cols "cell_1km,cell_100m,cell_10m,exact_coord" `
    --target-col "y_value" `
    --nuisance-cols "log_n_sites,has_primary_ref" `
    --output ".\10_discovery_funnel\f1_headroom_and_ceiling.json"
  ```

### Stage `F2` — Zero-CU CPU Fast Falsification & Anti-Leakage Audit
1. Build a lightweight (`< 5 min` local CPU) prototype evaluated strictly on **true outer holdout clusters** (Leave-One-Region/Study/Spatial-Block-Out or Pre-to-Post intervention).
2. **Mandatory Label-Flip Invariance Test**: Run the router/selector twice — once normally (`decisions_normal.json`) and once after scrambling/flipping all test-fold target labels (`decisions_scrambled.json`). Even a **single** changed decision triggers `LEAKAGE_DETECTED` (`exit 1`).
3. **Mandatory Falsification Placebos** (Mechanism/Econometrics track): Include pre-designation / pre-intervention placebos (`P > 0.10` null expected) or coarse-coordinate natural falsification strata (`--placebo-csv`).
4. Run `f2-leakage-audit` (outer-cluster paired percentile bootstrap `95% CI` against **both** `best_fixed` and `equal_weight`):
   ```powershell
   & $UV run python -B $CLI f2-leakage-audit `
     --paired-csv ".\10_discovery_funnel\f2_outer_paired.csv" `
     --higher-is-better false `
     --bootstrap-iters 10000 `
     --seed 20261206 `
     --decisions-normal-json ".\10_discovery_funnel\decisions_normal.json" `
     --decisions-scrambled-json ".\10_discovery_funnel\decisions_scrambled.json" `
     --placebo-csv ".\10_discovery_funnel\placebo_checks.csv" `
     --output ".\10_discovery_funnel\f2_pilot_and_leakage_audit.json"
   ```

### Stage `F3` — Mathematical Identification & Reviewer Kill-Shot Matrix
Run `f3-mechanism-audit --input-json mechanism.json --output mechanism_audit.json`. Record discipline, observation_model_premise, naive_baseline_audit, falsification_design, composed_moves and anti_pattern_mitigations. Specify sampling and estimand or declare pure theory. Classify the naive baseline as confronting a false premise, already known, or counter-intuitive minimalism. Name an intervention on an intermediate and predict a separately measured downstream outcome. Review each flagged pair and attach its specific ablation, design correction or scope restriction. An incremental baseline returns NO-GO_INCREMENTAL. Include both structured audit reports in the human F4 deliberation.

Document inside the blueprint ([DISCOVERY_FUNNEL_BLUEPRINT_TEMPLATE.md](./references/DISCOVERY_FUNNEL_BLUEPRINT_TEMPLATE.md)):
1. Exact mathematical equations, physical conservation / proper-scoring properties, and missing-modality masks (`m in {0,1}^M`).
2. **Reviewer Kill-Shot Table** (4–5 hardest skeptical questions paired with concrete falsifiable empirical tests that could overturn the claim).
3. Non-overlapping asset partition with sibling papers in the workspace (preventing self-plagiarism or double-publishing the same leaderboard).

### Stage `F4` — `GO / PIVOT / NO-GO` Verdict, Multi-Variant Figures & Human Gate
1. Synthesize `F0–F2` into `funnel_verdict.json` and `DISCOVERY_FUNNEL_BLUEPRINT.md`:
   ```powershell
   & $UV run python -B $CLI f4-verdict `
     --config-json ".\10_discovery_funnel\funnel_config.json" `
     --f0-json ".\10_discovery_funnel\f0_prior_art_verified.json" `
     --f1-json ".\10_discovery_funnel\f1_headroom_and_ceiling.json" `
     --f2-json ".\10_discovery_funnel\f2_pilot_and_leakage_audit.json" `
     --blueprint-md ".\10_discovery_funnel\DISCOVERY_FUNNEL_BLUEPRINT.md" `
     --output ".\10_discovery_funnel\funnel_verdict.json"
   ```
2. If visual diagnostics are needed, follow `journal-figure-craft` to generate `Variant A / B / C` (`159.20 mm` pure vector, `0` bitmaps, `0` overlaps) and present **all** variants for human choice.
3. Run an independent read-only double-blind verification pass to confirm zero upstream file mutation and exact numerical reproducibility.
4. **Pause and Present 3 Options (`GO` / `PIVOT` / `NO-GO`) to the User**:
   - Never auto-launch heavy GPU runs if `F1` or `F2` fails, and never silently discard a failed hypothesis without presenting the mined `PIVOT` wedges and boundary-analysis framing!

---

## Reference Materials
- Blueprint template: [DISCOVERY_FUNNEL_BLUEPRINT_TEMPLATE.md](./references/DISCOVERY_FUNNEL_BLUEPRINT_TEMPLATE.md)
- Four battle-tested 2026 case studies: [CASE_STUDIES_2026.md](./references/CASE_STUDIES_2026.md)
- Self-test suite: `uv run python -B "./scripts/test_funnel_cli.py"`
