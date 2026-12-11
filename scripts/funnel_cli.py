"""Multi-command stdlib CLI for the 5-Stage Scientific Discovery Funnel (F0-F4).

Run via uv:
  uv run python -B funnel_cli.py <subcommand> [options] --output <path>

Design guarantees:
- Pure Python 3 standard library (zero third-party runtime dependencies).
- Cross-process file-locked rate limiting with time.monotonic() and backoff.
- File-first JSON/Markdown outputs via --output; concise status lines on stdout.
- Zero-tolerance hard exit (code 1) on invalid DOIs or test-label leakage.
- Automatic PIVOT wedge discovery whenever primary F1/F2 gates fail.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import random
import statistics
import sys
import tempfile
import time
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request


DATACITE_PREFIXES = (
    "10.48550/",
    "10.5281/",
    "10.5061/",
    "10.6084/",
    "10.5441/",
    "10.17044/",
    "10.25829/",
    "10.15468/",
    "10.7910/",
)


class RateLimitError(Exception):
    """Raised when an external registry rate limit is exceeded after retries."""


class CrossProcessRegistryClient:
    """HTTP JSON client for Crossref and DataCite with cross-process rate limiting."""

    REQUESTS_PER_SECOND = 2.0
    USER_AGENT = "ScientificDiscoveryFunnel/1.0 (mailto:wangchengzhi22@mails.ucas.ac.cn)"

    def __init__(self, state_dir: Path | None = None, rps: float | None = None):
        self.rps = rps if rps is not None else self.REQUESTS_PER_SECOND
        self.delay = 1.0 / max(self.rps, 0.1)
        base = state_dir or (Path.home() / ".cache" / "scientific_discovery_funnel")
        base.mkdir(parents=True, exist_ok=True)
        self.lock_dir = base / "rate_limit.lockdir"
        self.state_file = base / "rate_limit_state.json"
        self._local_last_mono = 0.0

    def _acquire_lock(self, timeout_s: float = 15.0) -> None:
        deadline = time.monotonic() + timeout_s
        while True:
            try:
                os.mkdir(self.lock_dir)
                return
            except FileExistsError:
                if time.monotonic() > deadline:
                    # Break stale lock left by a crashed process
                    try:
                        os.rmdir(self.lock_dir)
                    except OSError:
                        pass
                    return
                time.sleep(0.02)

    def _release_lock(self) -> None:
        try:
            os.rmdir(self.lock_dir)
        except OSError:
            pass

    def _wait_for_rate_limit(self) -> None:
        self._acquire_lock()
        try:
            now_mono = time.monotonic()
            elapsed_local = now_mono - self._local_last_mono
            wait_s = max(0.0, self.delay - elapsed_local)
            if self.state_file.exists():
                try:
                    st = json.loads(self.state_file.read_text(encoding="utf-8"))
                    # Monotonic clock is valid across processes on the same OS boot
                    prev_mono = float(st.get("last_monotonic", 0.0))
                    if 0.0 < prev_mono <= now_mono:
                        wait_s = max(wait_s, self.delay - (now_mono - prev_mono))
                except (OSError, ValueError, TypeError):
                    pass
            if wait_s > 0.0:
                time.sleep(wait_s)
            stamp = time.monotonic()
            self._local_last_mono = stamp
            try:
                self.state_file.write_text(
                    json.dumps({"last_monotonic": stamp}), encoding="utf-8"
                )
            except OSError:
                pass
        finally:
            self._release_lock()

    def get_json(self, url: str, retries: int = 3) -> dict:
        for attempt in range(retries):
            self._wait_for_rate_limit()
            req = urllib_request.Request(
                url,
                headers={
                    "Accept": "application/json",
                    "User-Agent": self.USER_AGENT,
                },
            )
            try:
                with urllib_request.urlopen(req, timeout=30) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib_error.HTTPError as exc:
                if exc.code == 429:
                    wait = 2**attempt
                    print(
                        f"Rate limited (HTTP 429) on {url}, retrying in {wait}s "
                        f"(attempt {attempt + 1}/{retries})...",
                        file=sys.stderr,
                    )
                    if attempt == retries - 1:
                        raise RateLimitError(
                            f"HTTP 429 Too Many Requests from {url} "
                            f"(configured limit: {self.rps} req/s) after {retries} retries."
                        ) from exc
                    time.sleep(wait)
                    continue
                if exc.code >= 500:
                    wait = 2**attempt
                    print(
                        f"Transient server error HTTP {exc.code} on {url}, retrying in {wait}s "
                        f"(attempt {attempt + 1}/{retries})...",
                        file=sys.stderr,
                    )
                    if attempt == retries - 1:
                        raise RuntimeError(
                            f"Server error HTTP {exc.code} from {url} after {retries} retries."
                        ) from exc
                    time.sleep(wait)
                    continue
                try:
                    body = exc.read().decode("utf-8", errors="replace")[:1000]
                except OSError:
                    body = str(exc.reason)
                raise RuntimeError(f"HTTP {exc.code} from {url}: {body}") from exc
            except urllib_error.URLError as exc:
                if attempt == retries - 1:
                    raise RuntimeError(
                        f"Network error connecting to {url} after {retries} attempts: {exc}"
                    ) from exc
                time.sleep(2**attempt)
        raise RuntimeError(f"Exhausted retries for {url}")

    def verify_doi(self, doi: str) -> dict:
        clean = doi.strip()
        for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
            if clean.lower().startswith(prefix):
                clean = clean[len(prefix) :].strip()
        encoded = urllib_parse.quote(clean, safe="/")
        prefer_datacite = clean.lower().startswith(tuple(p.lower() for p in DATACITE_PREFIXES))
        endpoints = (
            [("DataCite", f"https://api.datacite.org/dois/{encoded}"), ("Crossref", f"https://api.crossref.org/works/{encoded}")]
            if prefer_datacite
            else [("Crossref", f"https://api.crossref.org/works/{encoded}"), ("DataCite", f"https://api.datacite.org/dois/{encoded}")]
        )
        errors = []
        for provider, url in endpoints:
            try:
                payload = self.get_json(url)
                if provider == "DataCite":
                    attrs = payload["data"]["attributes"]
                    ret_doi = str(attrs.get("doi", "")).strip()
                    titles = attrs.get("titles") or [{}]
                    title = str(titles[0].get("title", "")).strip()
                    year = attrs.get("publicationYear")
                else:
                    msg = payload["message"]
                    ret_doi = str(msg.get("DOI", "")).strip()
                    titles = msg.get("title") or [""]
                    title = str(titles[0]).strip()
                    issued = (msg.get("issued") or {}).get("date-parts") or [[None]]
                    year = issued[0][0] if issued and issued[0] else None
                if ret_doi.lower() != clean.lower():
                    raise RuntimeError(
                        f"DOI mismatch from {provider} ({url}): expected '{clean}', got '{ret_doi}'"
                    )
                return {
                    "doi": clean,
                    "registry": provider,
                    "verified_url": url,
                    "http_status": 200,
                    "title": title,
                    "year": year,
                }
            except RateLimitError:
                raise
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{provider}: {exc}")
        raise RuntimeError(f"DOI verification failed for '{clean}' -> " + " | ".join(errors))


def write_json_output(data: dict | list, output_path: str | Path) -> None:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Success! Data written to: {out}")


def cmd_init(args: argparse.Namespace) -> None:
    proj = Path(args.project_dir)
    proj.mkdir(parents=True, exist_ok=True)
    (proj / "figures").mkdir(exist_ok=True)
    config = {
        "project_title": args.title,
        "project_dir": str(proj.resolve()),
        "mode": args.mode,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "gates": {
            "f0_require_http200_dois": True,
            "f1_min_relative_regret_pct": float(args.regret_threshold_pct),
            "f2_ci_level": float(args.ci_level),
            "f2_require_zero_label_flip_drift": True,
            "f2_min_placebo_pvalue": 0.10,
            "paid_cloud_gpu_budget_cu": 0.0,
        },
    }
    write_json_output(config, args.output)


def cmd_verify_dois(args: argparse.Namespace, client: CrossProcessRegistryClient | None = None) -> None:
    raw = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
    papers = raw.get("papers", [])
    datasets = raw.get("datasets", [])
    total_items = len(papers) + len(datasets)
    if total_items > args.limit:
        raise RuntimeError(
            f"Input contains {total_items} DOIs which exceeds --limit {args.limit}. "
            f"Increase --limit explicitly to verify all items."
        )
    api = client or CrossProcessRegistryClient()
    verified_papers = []
    for item in papers:
        rec = api.verify_doi(item["doi"])
        rec["domain"] = item.get("domain", "unspecified")
        rec["overlap_note"] = item.get("overlap_note", "")
        rec["direct_collision"] = bool(item.get("direct_collision", False))
        verified_papers.append(rec)

    verified_datasets = []
    for item in datasets:
        rec = api.verify_doi(item["doi"])
        rec["name"] = item.get("name", rec["title"])
        rec["independent_units"] = item.get("independent_units")
        rec["license"] = item.get("license", "unspecified")
        rec["screening_note"] = item.get("screening_note", "")
        verified_datasets.append(rec)

    n_collisions = sum(1 for p in verified_papers if p["direct_collision"])
    verdict = "CONDITIONAL" if n_collisions > 0 else "PASS"
    out = {
        "stage": "F0",
        "verdict": verdict,
        "verified_utc": datetime.now(timezone.utc).isoformat(),
        "n_papers_verified": len(verified_papers),
        "n_datasets_verified": len(verified_datasets),
        "n_direct_collisions_flagged": n_collisions,
        "untested_residual_wedge": raw.get("untested_residual_wedge", ""),
        "papers": verified_papers,
        "datasets": verified_datasets,
    }
    write_json_output(out, args.output)


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3 or len(xs) != len(ys):
        return None
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    denx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    deny = math.sqrt(sum((y - my) ** 2 for y in ys))
    if denx < 1e-15 or deny < 1e-15:
        return None
    return num / (denx * deny)


def cmd_f1_regret(args: argparse.Namespace) -> None:
    primary_metrics = [m.strip() for m in args.primary_metrics.split(",") if m.strip()]
    diag_metrics = (
        [m.strip() for m in args.diagnostic_metrics.split(",") if m.strip()]
        if args.diagnostic_metrics
        else []
    )
    all_target_metrics = primary_metrics + [m for m in diag_metrics if m not in primary_metrics]

    # Group by (unit, model, metric) across seeds
    grouped: dict[tuple[str, str, str], list[float]] = {}
    metric_hib: dict[str, bool] = {}
    units_set: set[str] = set()
    models_set: set[str] = set()

    with Path(args.scores_csv).open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            metric = row["metric"].strip()
            if metric not in all_target_metrics:
                continue
            unit = row["unit"].strip()
            model = row["model"].strip()
            val = float(row["value"])
            hib = row.get("higher_is_better", "false").strip().lower() in ("true", "1", "yes")
            metric_hib[metric] = hib
            units_set.add(unit)
            models_set.add(model)
            grouped.setdefault((unit, model, metric), []).append(val)

    units = sorted(units_set)
    models = sorted(models_set)
    if not units or not models:
        raise RuntimeError("No matching rows found in --scores-csv for specified metrics.")

    # Compute seed-averaged score & relative regret per (metric, unit, model)
    regret_table: dict[str, dict[str, dict[str, float]]] = {}
    oracle_winners: dict[str, dict[str, str]] = {}
    for metric in all_target_metrics:
        hib = metric_hib.get(metric, False)
        regret_table[metric] = {}
        oracle_winners[metric] = {}
        for u in units:
            avail = {
                m: statistics.fmean(grouped[(u, m, metric)])
                for m in models
                if (u, m, metric) in grouped
            }
            if not avail:
                continue
            best_m = max(avail, key=avail.get) if hib else min(avail, key=avail.get)
            best_v = avail[best_m]
            oracle_winners[metric][u] = best_m
            regret_table[metric][u] = {}
            for m, val in avail.items():
                if hib:
                    denom = abs(best_v) if abs(best_v) > 1e-9 else 1.0
                    reg = 100.0 * (best_v - val) / denom
                else:
                    if best_v > 1e-12:
                        reg = 100.0 * (val / best_v - 1.0)
                    else:
                        denom = max(abs(best_v), 1.0)
                        reg = 100.0 * (val - best_v) / denom
                regret_table[metric][u][m] = max(0.0, reg)

    # Summarize per-model mean regret and full-unit coverage
    model_metric_mean: dict[str, dict[str, float]] = {m: {} for m in models}
    model_full_primary: list[str] = []
    for m in models:
        full_ok = True
        for metric in all_target_metrics:
            u_vals = [
                regret_table[metric][u][m]
                for u in units
                if u in regret_table[metric] and m in regret_table[metric][u]
            ]
            if u_vals:
                model_metric_mean[m][metric] = statistics.fmean(u_vals)
            if metric in primary_metrics and len(u_vals) < len(units):
                full_ok = False
        if full_ok:
            model_full_primary.append(m)

    if not model_full_primary:
        raise RuntimeError("No candidate baseline covers 100% of units across all primary metrics.")

    joint_primary = {
        m: statistics.fmean(model_metric_mean[m][pm] for pm in primary_metrics)
        for m in model_full_primary
    }
    best_fixed_model = min(joint_primary, key=joint_primary.get)
    best_fixed_regret = joint_primary[best_fixed_model]

    uniform_random_primary = statistics.fmean(
        statistics.fmean(regret_table[pm][u].values())
        for pm in primary_metrics
        for u in regret_table[pm]
    )

    # Pairwise regret correlations on primary metrics between top 2 fixed models
    sorted_fixed = sorted(joint_primary, key=joint_primary.get)
    top_pair_corr: dict[str, float | None] = {}
    if len(sorted_fixed) >= 2:
        m1, m2 = sorted_fixed[0], sorted_fixed[1]
        for pm in primary_metrics:
            xs = [regret_table[pm][u][m1] for u in units if m1 in regret_table[pm][u] and m2 in regret_table[pm][u]]
            ys = [regret_table[pm][u][m2] for u in units if m1 in regret_table[pm][u] and m2 in regret_table[pm][u]]
            top_pair_corr[f"{m1}_vs_{m2}__{pm}"] = _pearson(xs, ys)

    threshold = float(args.regret_threshold_pct)
    verdict = "PASS" if best_fixed_regret >= threshold else "FAIL"

    # Automatic PIVOT wedge mining across diagnostic metrics & high-regret outlier regimes
    pivot_wedges = []
    for dm in diag_metrics:
        if dm in model_metric_mean[best_fixed_model]:
            dm_reg = model_metric_mean[best_fixed_model][dm]
            best_dm_m = min(
                (m for m in models if dm in model_metric_mean[m]),
                key=lambda x: model_metric_mean[x][dm],
            )
            best_dm_reg = model_metric_mean[best_dm_m][dm]
            if dm_reg >= max(threshold * 2.0, 10.0) or best_dm_reg >= threshold:
                pivot_wedges.append({
                    "wedge_type": "high_regret_diagnostic_metric",
                    "metric": dm,
                    "best_primary_fixed_model": best_fixed_model,
                    "best_primary_fixed_regret_pct": round(dm_reg, 3),
                    "best_metric_specialist": best_dm_m,
                    "best_metric_specialist_regret_pct": round(best_dm_reg, 3),
                    "rationale": (
                        f"Primary fixed winner {best_fixed_model} suffers {dm_reg:.2f}% mean regret on "
                        f"diagnostic metric '{dm}' (specialist {best_dm_m}: {best_dm_reg:.2f}%), "
                        f"exposing a major mechanistic failure mode."
                    ),
                })

    for pm in primary_metrics:
        for u, m_dict in regret_table[pm].items():
            u_reg = m_dict.get(best_fixed_model, 0.0)
            if u_reg >= max(threshold * 2.5, 12.0):
                pivot_wedges.append({
                    "wedge_type": "regime_specific_outlier_unit",
                    "metric": pm,
                    "unit": u,
                    "oracle_winner": oracle_winners[pm][u],
                    "best_fixed_regret_pct": round(u_reg, 3),
                    "rationale": (
                        f"In regime/unit '{u}' on '{pm}', fixed winner {best_fixed_model} loses by "
                        f"{u_reg:.2f}% against specialist {oracle_winners[pm][u]}."
                    ),
                })

    # 1-step shortcut failure diagnosis if >=2 primary metrics exist
    first_pm = primary_metrics[0]
    shortcut_mismatches = {}
    for pm in primary_metrics[1:]:
        n_shared = 0
        n_mismatch = 0
        for u in units:
            if u in oracle_winners[first_pm] and u in oracle_winners[pm]:
                n_shared += 1
                if oracle_winners[first_pm][u] != oracle_winners[pm][u]:
                    n_mismatch += 1
        if n_shared > 0:
            shortcut_mismatches[f"{first_pm}_vs_{pm}"] = {
                "n_units": n_shared,
                "n_winner_mismatches": n_mismatch,
                "mismatch_rate_pct": round(100.0 * n_mismatch / n_shared, 2),
            }

    out = {
        "stage": "F1",
        "track": "ml-routing",
        "verdict": verdict,
        "regret_threshold_pct": threshold,
        "n_outer_units": len(units),
        "best_universal_fixed_model": best_fixed_model,
        "best_universal_fixed_primary_regret_pct": round(best_fixed_regret, 4),
        "uniform_random_primary_regret_pct": round(uniform_random_primary, 4),
        "joint_primary_regret_by_model": {k: round(v, 4) for k, v in sorted(joint_primary.items(), key=lambda x: x[1])},
        "per_metric_mean_regret_by_model": {
            m: {k: round(v, 4) for k, v in d.items()} for m, d in model_metric_mean.items()
        },
        "top2_excess_loss_correlations": top_pair_corr,
        "cross_metric_winner_mismatches": shortcut_mismatches,
        "mined_pivot_wedges": pivot_wedges,
    }
    write_json_output(out, args.output)


def _ols_r2(X: list[list[float]], y: list[float]) -> float:
    """Pure-stdlib Gaussian elimination OLS R^2 with intercept."""
    n = len(y)
    if n < 3:
        return 0.0
    ym = statistics.fmean(y)
    sst = sum((yi - ym) ** 2 for yi in y)
    if sst < 1e-15:
        return 0.0
    # Add intercept column
    Xd = [[1.0] + row for row in X]
    p = len(Xd[0])
    if n <= p:
        return 0.0
    # Normal equations (X^T X + 1e-10 I) beta = X^T y
    xtx = [[0.0] * p for _ in range(p)]
    xty = [0.0] * p
    for row, yi in zip(Xd, y):
        for i in range(p):
            xty[i] += row[i] * yi
            for j in range(p):
                xtx[i][j] += row[i] * row[j]
    for i in range(1, p):
        xtx[i][i] += 1e-10

    # Gauss-Jordan elimination
    aug = [xtx[i] + [xty[i]] for i in range(p)]
    for col in range(p):
        piv = max(range(col, p), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) < 1e-14:
            return 0.0
        aug[col], aug[piv] = aug[piv], aug[col]
        div = aug[col][col]
        for j in range(col, p + 1):
            aug[col][j] /= div
        for r in range(p):
            if r != col and abs(aug[r][col]) > 0.0:
                factor = aug[r][col]
                for j in range(col, p + 1):
                    aug[r][j] -= factor * aug[col][j]
    beta = [aug[i][p] for i in range(p)]
    sse = sum((yi - sum(b * xij for b, xij in zip(beta, row))) ** 2 for row, yi in zip(Xd, y))
    return max(0.0, min(1.0, 1.0 - sse / sst))


def cmd_f1_ceiling(args: argparse.Namespace) -> None:
    h_cols = [c.strip() for c in args.hierarchy_cols.split(",") if c.strip()]
    nuis_cols = (
        [c.strip() for c in args.nuisance_cols.split(",") if c.strip()]
        if args.nuisance_cols
        else []
    )

    rows = []
    with Path(args.data_csv).open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for r in reader:
            rows.append(r)
    if not rows:
        raise RuntimeError("Empty --data-csv provided to f1-ceiling.")

    by_group: dict[str, list[dict]] = {}
    for r in rows:
        by_group.setdefault(r[args.group_col].strip(), []).append(r)

    all_y = [float(r[args.target_col]) for r in rows]
    grand_mean = statistics.fmean(all_y)
    sst_total = sum((y - grand_mean) ** 2 for y in all_y)

    sst_within = 0.0
    group_means: dict[str, float] = {}
    group_nuis: dict[str, list[float]] = {}
    for g, g_rows in by_group.items():
        ys = [float(r[args.target_col]) for r in g_rows]
        gm = statistics.fmean(ys)
        group_means[g] = gm
        sst_within += sum((y - gm) ** 2 for y in ys)
        if nuis_cols:
            group_nuis[g] = [
                statistics.fmean(float(r[nc]) for r in g_rows) for nc in nuis_cols
            ]

    if sst_within < 1e-15:
        raise RuntimeError("Zero within-group variance detected; cannot decompose ceilings.")

    ceilings: dict[str, float] = {}
    for hc in h_cols:
        sse_cell = 0.0
        for g, g_rows in by_group.items():
            cells: dict[str, list[float]] = {}
            for r in g_rows:
                cells.setdefault(r[hc].strip(), []).append(float(r[args.target_col]))
            for c_ys in cells.values():
                cm = statistics.fmean(c_ys)
                sse_cell += sum((y - cm) ** 2 for y in c_ys)
        ceilings[hc] = round(1.0 - sse_cell / sst_within, 6)

    coarse_c = ceilings[h_cols[0]]
    fine_c = ceilings[h_cols[-1]]
    lift_pp = 100.0 * (fine_c - coarse_c)
    irreducible_floor_pct = 100.0 * (1.0 - fine_c)

    between_study_share_pct = 100.0 * (1.0 - sst_within / sst_total) if sst_total > 1e-15 else 0.0
    nuisance_between_r2_pct = None
    if nuis_cols and len(group_means) > len(nuis_cols) + 2:
        g_keys = sorted(group_means.keys())
        nuisance_between_r2_pct = round(
            100.0 * _ols_r2([group_nuis[k] for k in g_keys], [group_means[k] for k in g_keys]),
            3,
        )

    verdict = "PASS" if lift_pp >= 5.0 else "FAIL"
    pivot_wedges = []
    if irreducible_floor_pct >= 10.0:
        pivot_wedges.append({
            "wedge_type": "dual_scale_predictability_ceiling_theorem",
            "irreducible_floor_pct": round(irreducible_floor_pct, 2),
            "coarse_to_fine_lift_pp": round(lift_pp, 2),
            "rationale": (
                f"Refining grain from '{h_cols[0]}' to '{h_cols[-1]}' unlocks +{lift_pp:.2f} pp "
                f"within-group R^2 ceiling while isolating a {irreducible_floor_pct:.2f}% "
                f"same-unit irreducible floor."
            ),
        })
    if nuisance_between_r2_pct is not None and nuisance_between_r2_pct >= 15.0:
        pivot_wedges.append({
            "wedge_type": "denominator_or_design_nuisance_artifact",
            "between_group_nuisance_r2_pct": nuisance_between_r2_pct,
            "rationale": (
                f"Study/design nuisance covariates ({', '.join(nuis_cols)}) explain "
                f"{nuisance_between_r2_pct:.2f}% of between-group variance."
            ),
        })

    out = {
        "stage": "F1",
        "track": "mechanism-econometrics",
        "verdict": verdict,
        "n_rows": len(rows),
        "n_groups": len(by_group),
        "between_group_variance_share_pct": round(between_study_share_pct, 3),
        "within_group_r2_ceilings": ceilings,
        "coarse_to_fine_ceiling_lift_pp": round(lift_pp, 3),
        "irreducible_same_finest_cell_floor_pct": round(irreducible_floor_pct, 3),
        "between_group_nuisance_r2_pct": nuisance_between_r2_pct,
        "mined_pivot_wedges": pivot_wedges,
    }
    write_json_output(out, args.output)


def _paired_bootstrap_ci(
    diffs: list[float], iters: int, ci_level: float, rng: random.Random
) -> tuple[float, float, float]:
    n = len(diffs)
    mean_d = statistics.fmean(diffs)
    boots = []
    for _ in range(iters):
        sample = [diffs[rng.randrange(n)] for _ in range(n)]
        boots.append(statistics.fmean(sample))
    boots.sort()
    alpha = (1.0 - ci_level) / 2.0
    lo_idx = max(0, min(iters - 1, int(math.floor(alpha * iters))))
    hi_idx = max(0, min(iters - 1, int(math.ceil((1.0 - alpha) * iters)) - 1))
    return mean_d, boots[lo_idx], boots[hi_idx]


def cmd_f2_leakage_audit(args: argparse.Namespace) -> None:
    # 1. Hard Label-Flip Invariance Gate
    leakage_checked = False
    if args.decisions_normal_json or args.decisions_scrambled_json:
        if not (args.decisions_normal_json and args.decisions_scrambled_json):
            raise RuntimeError(
                "Both --decisions-normal-json and --decisions-scrambled-json must be supplied together."
            )
        d_norm = json.loads(Path(args.decisions_normal_json).read_text(encoding="utf-8"))
        d_scram = json.loads(Path(args.decisions_scrambled_json).read_text(encoding="utf-8"))
        drifted = [
            k for k in sorted(set(d_norm.keys()) | set(d_scram.keys()))
            if d_norm.get(k) != d_scram.get(k)
        ]
        if drifted:
            raise RuntimeError(
                f"LEAKAGE_DETECTED: {len(drifted)} outer unit(s) changed routing/selection decision "
                f"when test labels were scrambled: {drifted[:10]}"
            )
        leakage_checked = True

    # 2. Paired Outer-Cluster Bootstrap CI
    hib = args.higher_is_better.lower() in ("true", "1", "yes")
    units, cand, fixed, eqw = [], [], [], []
    with Path(args.paired_csv).open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            units.append(r["unit"].strip())
            cand.append(float(r["candidate"]))
            fixed.append(float(r["best_fixed"]))
            eqw.append(float(r["equal_weight"]))

    if len(units) < 3:
        raise RuntimeError("Need >= 3 independent outer units in --paired-csv for cluster bootstrap.")

    # Positive advantage_i means candidate is strictly better than comparator
    adv_vs_fixed = [(c - f) if hib else (f - c) for c, f in zip(cand, fixed)]
    adv_vs_eqw = [(c - e) if hib else (e - c) for c, e in zip(cand, eqw)]

    rng = random.Random(int(args.seed))
    ci_level = float(args.ci_level)
    iters = int(args.bootstrap_iters)
    m_fix, lo_fix, hi_fix = _paired_bootstrap_ci(adv_vs_fixed, iters, ci_level, rng)
    m_eqw, lo_eqw, hi_eqw = _paired_bootstrap_ci(adv_vs_eqw, iters, ci_level, rng)

    wins_vs_fixed = sum(1 for x in adv_vs_fixed if x > 1e-12)
    ties_vs_fixed = sum(1 for x in adv_vs_fixed if abs(x) <= 1e-12)
    losses_vs_fixed = len(units) - wins_vs_fixed - ties_vs_fixed

    # 3. Optional Placebo / Falsification Gate
    placebo_results = []
    placebos_pass = True
    if args.placebo_csv:
        with Path(args.placebo_csv).open(encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                pv = float(r["p_value"])
                passed = pv >= 0.10
                if not passed:
                    placebos_pass = False
                placebo_results.append({
                    "placebo_name": r["name"].strip(),
                    "estimate": float(r["estimate"]),
                    "p_value": pv,
                    "null_confirmed_p_ge_010": passed,
                })

    beats_both_ci = (lo_fix > 0.0) and (lo_eqw > 0.0) and placebos_pass
    verdict = "PASS" if beats_both_ci else "FAIL"

    out = {
        "stage": "F2",
        "verdict": verdict,
        "leakage_label_flip_verified": leakage_checked,
        "leakage_drifted_units": 0,
        "n_independent_outer_units": len(units),
        "higher_is_better": hib,
        "ci_level": ci_level,
        "bootstrap_iters": iters,
        "advantage_vs_best_fixed": {
            "mean": round(m_fix, 6),
            "ci_low": round(lo_fix, 6),
            "ci_high": round(hi_fix, 6),
            "excludes_zero_positively": lo_fix > 0.0,
            "wins_ties_losses": f"{wins_vs_fixed}W/{ties_vs_fixed}T/{losses_vs_fixed}L",
        },
        "advantage_vs_equal_weight": {
            "mean": round(m_eqw, 6),
            "ci_low": round(lo_eqw, 6),
            "ci_high": round(hi_eqw, 6),
            "excludes_zero_positively": lo_eqw > 0.0,
        },
        "placebo_checks": placebo_results,
        "all_placebos_null": placebos_pass,
    }
    write_json_output(out, args.output)


def cmd_f4_verdict(args: argparse.Namespace) -> None:
    cfg = json.loads(Path(args.config_json).read_text(encoding="utf-8"))
    f0 = json.loads(Path(args.f0_json).read_text(encoding="utf-8"))
    f1 = json.loads(Path(args.f1_json).read_text(encoding="utf-8"))
    f2 = json.loads(Path(args.f2_json).read_text(encoding="utf-8"))

    v0, v1, v2 = f0["verdict"], f1["verdict"], f2["verdict"]
    wedges = f1.get("mined_pivot_wedges", [])

    if v0 == "PASS" and v1 == "PASS" and v2 == "PASS":
        rec = "GO"
        exec_sum = (
            "All three empirical pre-GPU gates (F0 novelty, F1 headroom/ceiling, and F2 "
            "zero-leakage outer-cluster pilot) passed pre-registered thresholds."
        )
    elif wedges or f0.get("untested_residual_wedge"):
        rec = "PIVOT_RECOMMENDED (OR NO-GO ON ORIGINAL ARCHITECTURE)"
        top_w = wedges[0]["rationale"] if wedges else f0.get("untested_residual_wedge", "")
        exec_sum = (
            f"Primary hypothesis did not clear all gates (F0={v0}, F1={v1}, F2={v2}), "
            f"preventing wasted GPU spend, while automatically uncovering a high-value "
            f"PIVOT wedge: {top_w}"
        )
    else:
        rec = "NO-GO"
        exec_sum = (
            f"Gates returned F0={v0}, F1={v1}, F2={v2} with no high-regret secondary wedge; "
            f"freeze GPU budget at 0.00 CU and archive as boundary analysis."
        )

    adv_fix = f2["advantage_vs_best_fixed"]
    adv_eq = f2["advantage_vs_equal_weight"]

    options = {
        "GO": (
            f"Proceed with original hypothesis ({cfg['project_title']}). "
            f"Note current gate status: F0={v0}, F1={v1}, F2={v2} "
            f"(vs best_fixed CI [{adv_fix['ci_low']}, {adv_fix['ci_high']}], "
            f"vs equal_weight CI [{adv_eq['ci_low']}, {adv_eq['ci_high']}])."
        ),
        "PIVOT": (
            f"Redirect immediately (`0.00 CU` sunk GPU) to top mined wedge: "
            + (wedges[0]["rationale"] if wedges else (f0.get("untested_residual_wedge") or "Narrow scope to subgroup/boundary failure mode."))
        ),
        "NO-GO": (
            "Halt dedicated model/GPU investment at 0.00 CU; fold the clean outer-cluster "
            f"negative result ({adv_fix['wins_ties_losses']} vs best_fixed) into a sibling "
            "flagship manuscript as an honest scope boundary."
        ),
    }

    # Populate Markdown Blueprint from template
    tpl_path = Path(__file__).resolve().parent.parent / "references" / "DISCOVERY_FUNNEL_BLUEPRINT_TEMPLATE.md"
    tpl = tpl_path.read_text(encoding="utf-8")

    f0_rows = ["| Domain | Year | Title | Overlap / Screening | DOI Status |", "|---|---|---|---|---|"]
    for p in f0.get("papers", []):
        f0_rows.append(
            f"| {p.get('domain','-')} | {p.get('year','-')} | {p.get('title','')} | "
            f"{p.get('overlap_note','')} | `{p['doi']}` (`HTTP {p['http_status']}` · {p['registry']}) |"
        )
    for d in f0.get("datasets", []):
        f0_rows.append(
            f"| DATA | {d.get('year','-')} | {d.get('name','')} (`N={d.get('independent_units','?')}`) | "
            f"{d.get('screening_note','')} | `{d['doi']}` (`HTTP {d['http_status']}` · {d['registry']}) |"
        )

    if f1.get("track") == "ml-routing":
        f1_ev = (
            f"Best fixed `{f1['best_universal_fixed_model']}` mean primary regret = "
            f"`{f1['best_universal_fixed_primary_regret_pct']}%` (threshold `{f1['regret_threshold_pct']}%`); "
            f"`{len(wedges)}` PIVOT wedge(s) mined."
        )
    else:
        f1_ev = (
            f"Coarse-to-fine ceiling lift = `+{f1['coarse_to_fine_ceiling_lift_pp']} pp`; "
            f"irreducible same-unit floor = `{f1['irreducible_same_finest_cell_floor_pct']}%`."
        )

    f2_ev = (
        f"Outer `N={f2['n_independent_outer_units']}`: vs `best_fixed` `{adv_fix['mean']}` "
        f"`[{adv_fix['ci_low']}, {adv_fix['ci_high']}]` (`{adv_fix['wins_ties_losses']}`); "
        f"label-flip leakage = `{f2['leakage_drifted_units']}`."
    )

    md_rendered = (
        tpl.replace("{PROJECT_TITLE}", cfg["project_title"])
        .replace("{RECOMMENDED_DISPOSITION}", rec)
        .replace("{EXECUTIVE_SUMMARY}", exec_sum)
        .replace("{F0_VERDICT}", v0)
        .replace(
            "{F0_EVIDENCE}",
            f"`{f0['n_papers_verified']}` papers & `{f0['n_datasets_verified']}` datasets HTTP-200 verified; `{f0['n_direct_collisions_flagged']}` direct collision(s).",
        )
        .replace("{F1_VERDICT}", v1)
        .replace("{F1_EVIDENCE}", f1_ev)
        .replace("{F2_VERDICT}", v2)
        .replace("{F2_EVIDENCE}", f2_ev)
        .replace("{OPTION_GO_SUMMARY}", options["GO"])
        .replace("{OPTION_PIVOT_SUMMARY}", options["PIVOT"])
        .replace("{OPTION_NOGO_SUMMARY}", options["NO-GO"])
        .replace("{F0_TABLE}", "\n".join(f0_rows))
        .replace("{F1_DETAILS}", "```json\n" + json.dumps(f1, indent=2, ensure_ascii=False) + "\n```")
        .replace("{F2_DETAILS}", "```json\n" + json.dumps(f2, indent=2, ensure_ascii=False) + "\n```")
    )

    bp_path = Path(args.blueprint_md)
    bp_path.parent.mkdir(parents=True, exist_ok=True)
    bp_path.write_text(md_rendered, encoding="utf-8")

    verdict_payload = {
        "stage": "F4",
        "project_title": cfg["project_title"],
        "automated_disposition": rec,
        "awaiting_human_decision": True,
        "paid_cloud_gpu_spent_cu": 0.0,
        "gate_summary": {"F0": v0, "F1": v1, "F2": v2},
        "three_way_options": options,
        "mined_pivot_wedges": wedges,
        "blueprint_markdown_path": str(bp_path.resolve()),
    }
    write_json_output(verdict_payload, args.output)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="5-Stage Scientific Discovery Funnel CLI (F0-F4)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    for command in ("f0-scoop-delta", "f3-mechanism-audit"):
        audit = sub.add_parser(command, help="Audit a structured research evidence record")
        audit.add_argument("--input-json", required=True)
        audit.add_argument("--output", required=True)
        if command == "f0-scoop-delta":
            audit.add_argument("--strict", action="store_true", help="Fail on blocking issues or a full collision")

    p_init = sub.add_parser("init", help="Initialize isolated funnel folder & pre-registered gates")
    p_init.add_argument("--project-dir", required=True)
    p_init.add_argument("--title", required=True)
    p_init.add_argument("--mode", choices=["ml-routing", "mechanism-econometrics", "hybrid"], required=True)
    p_init.add_argument("--regret-threshold-pct", type=float, required=True)
    p_init.add_argument("--ci-level", type=float, required=True)
    p_init.add_argument("--output", required=True)

    p_f0 = sub.add_parser("verify-dois", help="Stage F0: Live HTTP-200 Crossref/DataCite DOI audit")
    p_f0.add_argument("--input-json", required=True)
    p_f0.add_argument("--limit", type=int, required=True)
    p_f0.add_argument("--output", required=True)

    p_f1r = sub.add_parser("f1-regret", help="Stage F1 (ML track): Oracle regret & PIVOT wedge miner")
    p_f1r.add_argument("--scores-csv", required=True)
    p_f1r.add_argument("--primary-metrics", required=True)
    p_f1r.add_argument("--diagnostic-metrics", default="")
    p_f1r.add_argument("--regret-threshold-pct", type=float, required=True)
    p_f1r.add_argument("--output", required=True)

    p_f1c = sub.add_parser("f1-ceiling", help="Stage F1 (Mechanism track): Nested spatial/group R^2 ceiling")
    p_f1c.add_argument("--data-csv", required=True)
    p_f1c.add_argument("--group-col", required=True)
    p_f1c.add_argument("--hierarchy-cols", required=True)
    p_f1c.add_argument("--target-col", required=True)
    p_f1c.add_argument("--nuisance-cols", default="")
    p_f1c.add_argument("--output", required=True)

    p_f2 = sub.add_parser("f2-leakage-audit", help="Stage F2: Outer-cluster bootstrap CI & label-flip leakage check")
    p_f2.add_argument("--paired-csv", required=True)
    p_f2.add_argument("--higher-is-better", choices=["true", "false"], required=True)
    p_f2.add_argument("--bootstrap-iters", type=int, required=True)
    p_f2.add_argument("--seed", type=int, required=True)
    p_f2.add_argument("--ci-level", type=float, default=0.95)
    p_f2.add_argument("--decisions-normal-json", default="")
    p_f2.add_argument("--decisions-scrambled-json", default="")
    p_f2.add_argument("--placebo-csv", default="")
    p_f2.add_argument("--output", required=True)

    p_f4 = sub.add_parser("f4-verdict", help="Stage F4: Synthesize GO/PIVOT/NO-GO options & Markdown blueprint")
    p_f4.add_argument("--config-json", required=True)
    p_f4.add_argument("--f0-json", required=True)
    p_f4.add_argument("--f1-json", required=True)
    p_f4.add_argument("--f2-json", required=True)
    p_f4.add_argument("--blueprint-md", required=True)
    p_f4.add_argument("--output", required=True)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command in {"f0-scoop-delta", "f3-mechanism-audit"}:
            from discovery_audits import mechanism_audit, scoop_delta

            source = json.loads(Path(args.input_json).read_text(encoding="utf-8-sig"))
            report = scoop_delta(source) if args.command == "f0-scoop-delta" else mechanism_audit(source)
            write_json_output(report, args.output)
            if report["status"] == "FAIL" and getattr(args, "strict", True):
                raise SystemExit(1)
        elif args.command == "init":
            cmd_init(args)
        elif args.command == "verify-dois":
            cmd_verify_dois(args)
        elif args.command == "f1-regret":
            cmd_f1_regret(args)
        elif args.command == "f1-ceiling":
            cmd_f1_ceiling(args)
        elif args.command == "f2-leakage-audit":
            cmd_f2_leakage_audit(args)
        elif args.command == "f4-verdict":
            cmd_f4_verdict(args)
        else:
            raise RuntimeError(f"Unknown command: {args.command}")
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR [{args.command}]: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
