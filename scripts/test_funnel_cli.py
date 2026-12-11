"""Deterministic unit & live smoke tests for scientific-discovery-funnel CLI."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile

CLI_PATH = Path(__file__).resolve().parent / "funnel_cli.py"
sys.path.insert(0, str(CLI_PATH.parent))
import funnel_cli  # noqa: E402


def run_cli(*args: str, expect_ok: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        [sys.executable, "-B", str(CLI_PATH), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if expect_ok and proc.returncode != 0:
        raise AssertionError(f"CLI failed unexpectedly:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    if not expect_ok and proc.returncode == 0:
        raise AssertionError(f"Expected CLI to fail (exit != 0), got 0:\n{proc.stdout}")
    return proc


def test_ml_funnel_and_pivot_wedge_discovery(tmp: Path) -> None:
    proj = tmp / "moe_funnel"
    cfg = proj / "funnel_config.json"
    run_cli(
        "init",
        "--project-dir", str(proj),
        "--title", "Wildlife Multimodal MoE Test",
        "--mode", "ml-routing",
        "--regret-threshold-pct", "5.0",
        "--ci-level", "0.95",
        "--output", str(cfg),
    )
    assert cfg.exists()

    # 1. Stage F0 Live Smoke Test (1 Crossref + 1 DataCite DOI)
    f0_in = proj / "f0_in.json"
    f0_out = proj / "f0_verified.json"
    f0_in.write_text(
        json.dumps({
            "untested_residual_wedge": "Out-of-park radial displacement conservation under missing rasters",
            "papers": [
                {
                    "domain": "A",
                    "doi": "10.1038/s41559-026-03205-z",
                    "overlap_note": "Cross-study local accuracy benchmark",
                    "direct_collision": False,
                },
                {
                    "domain": "C",
                    "doi": "10.48550/arXiv.2402.08698",
                    "overlap_note": "AMEND trajectory MoE routing",
                    "direct_collision": True,
                },
            ],
            "datasets": [
                {
                    "name": "BioTIME 2.0",
                    "doi": "10.5281/zenodo.15222193",
                    "independent_units": 107,
                    "license": "CC-BY-4.0",
                    "screening_note": "Multi-site terrestrial assemblages",
                }
            ],
        }),
        encoding="utf-8",
    )
    run_cli("verify-dois", "--input-json", str(f0_in), "--limit", "10", "--output", str(f0_out))
    f0_res = json.loads(f0_out.read_text(encoding="utf-8"))
    assert f0_res["verdict"] == "CONDITIONAL"
    assert f0_res["n_papers_verified"] == 2
    assert f0_res["n_datasets_verified"] == 1

    # Verify --limit enforcement & ghost DOI hard-fail
    run_cli("verify-dois", "--input-json", str(f0_in), "--limit", "1", "--output", str(proj / "fail.json"), expect_ok=False)
    bad_in = proj / "bad_doi.json"
    bad_in.write_text(json.dumps({"papers": [{"doi": "10.9999/definitely-nonexistent-ghost-doi-2099"}], "datasets": []}), encoding="utf-8")
    run_cli("verify-dois", "--input-json", str(bad_in), "--limit", "5", "--output", str(proj / "fail2.json"), expect_ok=False)

    # 2. Stage F1 Regret (<5% primary regret -> FAIL, but >40% diagnostic w1 regret -> PIVOT wedge!)
    scores_csv = proj / "scores.csv"
    rows = ["unit,seed,model,metric,value,higher_is_better"]
    parks = ["P1", "P2", "P3", "P4", "P5"]
    for p in parks:
        for s in (1, 2):
            # F5a is within ~1.5% on primary metrics nll & es72, but loses badly on w1_72h
            rows.append(f"{p},{s},F5a,nll,1.01,false")
            rows.append(f"{p},{s},F6,nll,1.04,false")
            rows.append(f"{p},{s},F1,nll,1.15,false")
            rows.append(f"{p},{s},F5a,es72,102.0,false")
            rows.append(f"{p},{s},F6,es72,100.0,false")
            rows.append(f"{p},{s},F1,es72,118.0,false")
            # Diagnostic wedge: w1_72h
            rows.append(f"{p},{s},F5a,w1_72h,152.0,false")
            rows.append(f"{p},{s},F6,w1_72h,100.0,false")
            rows.append(f"{p},{s},F1,w1_72h,140.0,false")
    scores_csv.write_text("\n".join(rows) + "\n", encoding="utf-8")

    f1_out = proj / "f1_regret.json"
    run_cli(
        "f1-regret",
        "--scores-csv", str(scores_csv),
        "--primary-metrics", "nll,es72",
        "--diagnostic-metrics", "w1_72h",
        "--regret-threshold-pct", "5.0",
        "--output", str(f1_out),
    )
    f1_res = json.loads(f1_out.read_text(encoding="utf-8"))
    assert f1_res["verdict"] == "FAIL"
    assert f1_res["best_universal_fixed_model"] == "F5a"
    assert f1_res["best_universal_fixed_primary_regret_pct"] < 5.0
    assert any(w["metric"] == "w1_72h" for w in f1_res["mined_pivot_wedges"])

    # 3. Stage F2 Leakage Audit (0 drift pass + >0 drift hard fail!)
    paired_csv = proj / "paired.csv"
    paired_csv.write_text(
        "unit,candidate,best_fixed,equal_weight\n"
        "P1,102.5,102.0,103.0\n"
        "P2,101.8,102.0,103.2\n"
        "P3,103.1,102.0,102.9\n"
        "P4,102.0,102.0,103.5\n"
        "P5,102.2,102.0,102.8\n",
        encoding="utf-8",
    )
    d_norm = proj / "d_norm.json"
    d_scram_ok = proj / "d_scram_ok.json"
    d_scram_leak = proj / "d_scram_leak.json"
    decisions = {p: "F5a" for p in parks}
    d_norm.write_text(json.dumps(decisions), encoding="utf-8")
    d_scram_ok.write_text(json.dumps(decisions), encoding="utf-8")
    leaked = dict(decisions)
    leaked["P3"] = "F6"
    d_scram_leak.write_text(json.dumps(leaked), encoding="utf-8")

    # Leaked decisions MUST exit 1!
    proc_leak = run_cli(
        "f2-leakage-audit",
        "--paired-csv", str(paired_csv),
        "--higher-is-better", "false",
        "--bootstrap-iters", "2000",
        "--seed", "42",
        "--decisions-normal-json", str(d_norm),
        "--decisions-scrambled-json", str(d_scram_leak),
        "--output", str(proj / "f2_leak.json"),
        expect_ok=False,
    )
    assert "LEAKAGE_DETECTED" in proc_leak.stderr

    # Clean decisions succeed and report FAIL on statistical gate (CI spans zero)
    f2_out = proj / "f2_clean.json"
    run_cli(
        "f2-leakage-audit",
        "--paired-csv", str(paired_csv),
        "--higher-is-better", "false",
        "--bootstrap-iters", "2000",
        "--seed", "42",
        "--decisions-normal-json", str(d_norm),
        "--decisions-scrambled-json", str(d_scram_ok),
        "--output", str(f2_out),
    )
    f2_res = json.loads(f2_out.read_text(encoding="utf-8"))
    assert f2_res["leakage_label_flip_verified"] is True
    assert f2_res["verdict"] == "FAIL"

    # 4. Stage F4 Verdict & Blueprint Generation
    bp_md = proj / "DISCOVERY_FUNNEL_BLUEPRINT.md"
    f4_out = proj / "funnel_verdict.json"
    run_cli(
        "f4-verdict",
        "--config-json", str(cfg),
        "--f0-json", str(f0_out),
        "--f1-json", str(f1_out),
        "--f2-json", str(f2_out),
        "--blueprint-md", str(bp_md),
        "--output", str(f4_out),
    )
    f4_res = json.loads(f4_out.read_text(encoding="utf-8"))
    assert "PIVOT" in f4_res["automated_disposition"]
    assert f4_res["awaiting_human_decision"] is True
    assert bp_md.exists() and "w1_72h" in bp_md.read_text(encoding="utf-8")


def test_mechanism_ceiling_decomposition(tmp: Path) -> None:
    csv_path = tmp / "sites.csv"
    rows = ["study_id,cell_1km,cell_10m,exact_coord,y_value,log_n_sites"]
    # 6 studies; inside each study, 2 sites share the same 1-km cell with very different 10-m habitats
    for s_idx in range(1, 7):
        base = s_idx * 2.0
        log_n = 1.0 + 0.5 * s_idx
        # Site A1 & A2 in same 1km cell, same 10m cell (small irreducible noise)
        rows.append(f"S{s_idx},K1,M1,C1,{base + 0.10},{log_n}")
        rows.append(f"S{s_idx},K1,M1,C1,{base + 0.20},{log_n}")
        # Site B1 & B2 in same 1km cell K1, but distinct 10m cell M2 (huge sub-km signal!)
        rows.append(f"S{s_idx},K1,M2,C2,{base + 2.10},{log_n}")
        rows.append(f"S{s_idx},K1,M2,C2,{base + 2.25},{log_n}")
        # Site C1 in second 1km cell K2
        rows.append(f"S{s_idx},K2,M3,C3,{base + 3.50},{log_n}")

    csv_path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    out_json = tmp / "f1_ceiling.json"
    run_cli(
        "f1-ceiling",
        "--data-csv", str(csv_path),
        "--group-col", "study_id",
        "--hierarchy-cols", "cell_1km,cell_10m,exact_coord",
        "--target-col", "y_value",
        "--nuisance-cols", "log_n_sites",
        "--output", str(out_json),
    )
    res = json.loads(out_json.read_text(encoding="utf-8"))
    assert res["verdict"] == "PASS"
    assert res["within_group_r2_ceilings"]["cell_10m"] > res["within_group_r2_ceilings"]["cell_1km"] + 0.30
    assert res["between_group_nuisance_r2_pct"] > 95.0


def test_structured_audits(tmp: Path) -> None:
    from discovery_audits import AXES, PAIRS, ROLES
    from copy import deepcopy

    def audit(command, doc, expected_code=0, strict=False):
        src, out = tmp / "audit-input.json", tmp / "audit-output.json"
        src.write_text(json.dumps(doc), encoding="utf-8")
        args = ["--input-json", str(src), "--output", str(out)]
        proc = run_cli(command, *args, *(["--strict"] if strict else []), expect_ok=expected_code == 0)
        assert proc.returncode == expected_code
        return json.loads(out.read_text(encoding="utf-8"))

    prior = dict(id="p1", title="Example", year=2025, evidence_level="abstract_only",
                 what_they_did="Estimated bias in observed counts.",
                 what_step_was_missed="Separate censoring from true occupancy by repeated sampling.")
    base = dict(research_problem="Observation bias", claimed_novelty="Recover latent occupancy",
                signature_terms=["latent occupancy estimation", "repeat visit counts", "detection probability shift"],
                alias_terms=[dict(community="economics", term="partial identification bounds"),
                             dict(community="survival analysis", term="informative right censoring")],
                query_roles=dict(zip(ROLES, ["wildlife surveys", "latent occupancy", "informative censoring", "repeat visits"])),
                prior_works=[], one_sentence_delta="Unlike P1, which pools counts, we isolate detection bias across visits.")
    f0 = "f0-scoop-delta"
    assert audit(f0, base)["worst_case_novelty_level"] == 5
    for matched in range(5):
        doc = deepcopy(base)
        axes = {key: i < matched for i, key in enumerate(AXES)}
        doc["prior_works"] = [dict(prior, axis_match=dict.fromkeys(AXES, False)), dict(prior, id="p2", axis_match=axes)]
        result = audit(f0, doc)
        assert result["worst_case_novelty_level"] == 5 - matched
        assert result["prior_works"][1]["matched_axes"] == matched
        assert bool(result["warnings"]) == (matched >= 2)
        assert result["verdict"] == ("PASS", "PASS", "PASS", "CONDITIONAL", "COLLISION_STOP")[matched]
    doc["prior_works"][1]["evidence_level"] = "fulltext_method"
    assert audit(f0, doc, 1, strict=True)["warnings"] == []
    for key, bad in [
        ("alias_terms", [dict(community="econ", term="latent occupancy estimation"), base["alias_terms"][1]]),
        ("alias_terms", [base["alias_terms"][0]] * 2),
        ("signature_terms", ["deep learning", "machine learning", "transformer"]),
        ("signature_terms", ["only one phrase"]),
        ("query_roles", dict.fromkeys(ROLES, "same query")),
        ("query_roles", {}),
        ("one_sentence_delta", "Our method uses a different pattern."),
        ("one_sentence_delta", "Unlike P1, our work is interesting and timely."),
        ("one_sentence_delta", "Unlike P1, our work applies a different framework."),
        ("prior_works", [dict(prior, axis_match=dict.fromkeys(AXES, False),
                              what_step_was_missed="Combines X and Y for the first time.")])]:
        result = audit(f0, dict(base, **{key: bad}), 1, strict=True)
        assert result["blocking_issues"] and result["verdict"] == "CONDITIONAL"
    doc = deepcopy(base)
    doc["alias_terms"][0]["term"] = "latent occupancy estimation wage bounds"
    assert audit(f0, doc)["status"] == "FAIL"  # exactly 60%, non-strict
    doc = dict(base, one_sentence_delta="不同于只统计样本数的研究，我们用重复调查估计漏检概率。")
    assert audit(f0, doc)["verdict"] == "PASS"
    doc["prior_works"] = [dict(prior, axis_match={k: k == "core_mechanism" for k in AXES})]
    assert audit(f0, doc)["warnings"]

    f3 = "f3-mechanism-audit"
    base = dict(discipline="EcoEnv", observation_model_premise=dict(status="declared",
                sampling_or_ruler_mechanism="Sites are surveyed at varying intervals.", estimand="Occupied sites in the survey area"),
                naive_baseline_audit=dict(naive_version="Regress the raw counts on site area.",
                branch="confronts_false_premise", false_premise_or_belief_evidence="Missed visits censor raw counts."),
                falsification_design=dict(load_bearing_variable="visit_intensity",
                predicted_downstream_metric="held-out occupancy error", negative_control_intervention="Permute visit dates.",
                predicted_direction="Error increases."), composed_moves=[], anti_pattern_mitigations={})
    assert audit(f3, base)["verdict"] == "PASS"
    for key, value in (("status", "unknown"), ("estimand", "short"), ("sampling_or_ruler_mechanism", "")):
        doc = deepcopy(base)
        doc["observation_model_premise"][key] = value
        assert audit(f3, doc, 1)["verdict"] == "FAIL"
    doc = dict(base, observation_model_premise={"status": "n_a_pure_theory"})
    assert audit(f3, doc)["verdict"] == "PASS"
    for branch, verdict in (("incremental_known", "NO-GO_INCREMENTAL"), ("counter_intuitive_minimalism", "PASS")):
        doc = deepcopy(base)
        doc["naive_baseline_audit"]["branch"] = branch
        assert audit(f3, doc, int(verdict != "PASS"))["verdict"] == verdict
    for metric in ("VISIT Intensity", "change in visit-intensity", "intensity"):
        doc = deepcopy(base)
        doc["falsification_design"]["predicted_downstream_metric"] = metric
        assert "TAUTOLOGICAL_NEGATIVE_CONTROL" in audit(f3, doc, 1)["blocking_issues"]
    for flag, (left, right, remedy) in PAIRS.items():
        doc = dict(base, composed_moves=[left, right])
        assert remedy in " ".join(audit(f3, doc, 1)["blocking_issues"])
        doc["anti_pattern_mitigations"] = {flag: remedy}
        assert audit(f3, doc)["triggered_anti_patterns"] == [flag]


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        test_ml_funnel_and_pivot_wedge_discovery(tmp)
        test_mechanism_ceiling_decomposition(tmp)
        test_structured_audits(tmp)
    print("ALL_SCIENTIFIC_DISCOVERY_FUNNEL_TESTS_PASS")


if __name__ == "__main__":
    main()
