# Four Battle-Tested Discovery Funnel Case Studies (2026)

## Case 1 — ML / MoE Routing Track (`NO-GO` -> High-Impact `PIVOT` to *NEE / PNAS*)
- **Initial Proposal**: Train a full 4-modality deep `EcoGate-MoE` router across multi-continent wildlife GPS tracking datasets.
- **What the Funnel Caught (`0.00 CU` CPU)**:
  - **`F0`**: Live arXiv/Crossref check surfaced `MoveBench` (`10.48550/arXiv.2609.15780`, 2026) and `HydroMoE` (`10.1038/s43247-026-03799-z`, 2026), narrowing pure novelty.
  - **`F1`**: Across 7 parks (`24` runs), fixed `MoveFormer (F5a)` already achieved **`2.45%`** mean relative regret (`< 5.0%` gate -> `FAIL`), and individual excess losses between top experts correlated positively (`r = 0.63–0.68`). **Automatic `PIVOT` scan** simultaneously discovered that `72h W1` radial displacement regret exploded to **`55.29%`** (`31.21%` under physics-conserving `RadialSafe_v2`).
  - **`F2`**: Zero-leakage Leave-One-Park-Out routing (`0/24` label-flip drift) scored `0W / 5T / 2L` vs. fixed `F5a`, and 8-elephant closed-loop mixture CIs spanned zero (`[-112.6, +29.3] m`).
- **Outcome**: Saved 100% of planned GPU training budget (`NO-GO` on MoE superiority paper) and **pivoted** immediately into a flagship *Nature Ecology & Evolution / PNAS* paper unifying the 1-step selection paradox (`87.5%` 72h failure), `72h W1` radial conservation, `11.95×` spatial conflict false-alarm surge, and honest negative MoE boundary!

## Case 2 — Multi-Scale Spatial & Mechanism Track (Ceiling Decomposition + Precision Falsification)
- **Initial Question**: Why do published `1-km` global biodiversity models (`SBM/BRM/BTM`) collapse to negative local $R^2$ on unseen studies?
- **Funnel Execution**:
  - **`F1` (`f1-ceiling`)**: Pure nested spatial variance decomposition across `31,097` PREDICTS sites proved `1-km` grids mathematically cap within-study $R^2$ at `64.5%–67.3%`, `10-m` grids lift the ceiling to `84.7%–89.1%` (`+20 pp`), `10.5%–14.6%` sits at identical coordinates (irreducible noise floor), and `Study_max` rescaling injects `39.3%–42.2%` between-study design noise.
  - **`F2` Falsification**: Fine-grain `10-m` distillation gains concentrated strictly in exact-GPS studies and vanished in coarse rounded-coordinate studies (`natural placebo`), while transferring zero-shot to `>10 km` `BioTIME 2.0` sites (`+0.0120` vs `-0.0082`, `P = 0.0089`).
- **Outcome**: Framed a *Nature Ecology & Evolution* theorem-and-mechanism paper (*Dual-scale predictability ceilings of local terrestrial biodiversity from space*).

## Case 3 — Causal & Spatial Policy Track (Sign Decomposition + Pre-Designation Placebo + AOA)
- **Initial Question**: Do positive satellite vegetation spillovers around `30×30` protected areas reflect true biodiversity gains?
- **Funnel Execution**:
  - **`F0/F1`**: Replicating Cumming's 2020 Australian `CAPAD` spillover archive (`71.47%` either-sign contrast) revealed that splitting signs isolates **`30.92%` strictly positive** vs **`55.24%` negative** boundaries.
  - **`F2` Causal & Placebo Gate**: Colliding strictly positive vegetation-spillover polygons with ground flora (`sPlotOpen × GloNAF × GRIIS`) exposed narrow-native losses (`-0.99 pp`) and alien/invasive surges (`+3.55 pp` / `+1.23 pp`), while `2,412` pre-gazettal future-reserve plots stayed cleanly null (`P = 0.53–0.93`). Meyer–Pebesma `AOA` prevented blind extrapolation across `2.38M km²` tropical/montane monitoring gaps.
- **Outcome**: Delivered a 5-pillar *Nature* manuscript (*Satellite greening at protected-area boundaries masks community erosion*).

## Case 4 — Evaluator & RLVR Track (Adversarial Anti-Reward-Hacking Gate)
- **Funnel Execution**: Before scaling RLVR training or claiming human-readability gains, `F2` pitted the candidate reward (`DualScaleWMBE`) against three degenerate reward-hackers (`Chopper-Bot` inflating Flesch `+9.59` pts, `Marker-Stripper`, `Fact-Dropper`), requiring **`0/24` (`0.0%`) false pass rate** alongside held-out human eye-tracking (`OneStop` 10-fold article CV) and blind revision benchmarks (`Beemo` / `IteraTeR`).
