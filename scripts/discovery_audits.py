"""Deterministic F0 and F3 evidence-record audits."""
import re
import unicodedata

AXES = ("problem_framing", "core_mechanism", "key_insight", "application_domain")
ROLES = ("broad_domain", "method_signature", "adjacent_problem", "escape_mechanism")
STOP = set("a an the and or of for in on by with from to as at using".split())
PAIRS = {
    "AP_DECOMP_PROXY": ("heterogeneous_decomposition", "self_supervised_or_proxy_target",
                        "Derive the decomposition and cross both switches in a 2x2 ablation."),
    "AP_DECOMP_PRIOR": ("heterogeneous_decomposition", "structural_prior_encoding",
                        "Switch decomposition and prior independently in an isolated 2x2 ablation."),
    "AP_DECOMP_OPERATOR": ("heterogeneous_decomposition", "operator_substitution",
                           "Test a homogeneous baseline and compare groups at fixed operator."),
    "AP_POST_STRATA_FLEX_ML": ("post_treatment_or_outcome_stratification", "flexible_ml_control",
                               "Stratify strictly on covariates measured before treatment."),
    "AP_SYNTHETIC_BENCH_BROAD_LAW": ("synthetic_only_diagnostic", "universal_empirical_claim",
                                     "Measure transfer on a real cohort or narrow the claim to the benchmark."),
}


def words(value):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold())


def norm(value):
    return " ".join(words(value))


def populated(value, minimum=1):
    return isinstance(value, str) and len(value.strip()) >= minimum


def substantive(value):
    if not populated(value, 12):
        return False
    if re.search(r"(?:uses? a different pattern|appl(?:y|ies) a different framework|adopts? a novel framework)", value, re.I):
        return False
    combination = re.search(r"\bcombin(?:e[sd]?|ing)\b.+?\band\b", value, re.I)
    if not combination:
        return True
    return observable_change(value[combination.end():])


def observable_change(value):
    return bool(re.search(
        r"\b(?:reduc|bound|preserv|estimat|recover|identif|measur|isolat|prevent|predict|detect|quantif|separat|enabl|"
        r"deriv|construct|extend|drop|remov|relax|test|yield|improv|distinguish|expos|locali[sz]|resolv|calibrat|"
        r"correct|increas|decreas|shift|lower|outperform|eliminat|retain|show|conserv|model|reveal)\w*\s+\S+"
        r"|(?:估计|识别|隔离|分离|保留|降低|放宽|测量|检验|推导|构造|提高|揭示|量化|校正|消除|恢复|预测).{1,}", value, re.I))


def scoop_delta(doc):
    issues, warnings, papers = [], [], []
    if not all(populated(doc.get(k)) for k in ("research_problem", "claimed_novelty")):
        issues.append("Describe the research problem and claimed novelty.")
    signatures = doc.get("signature_terms", [])
    vocabulary = set()
    normalized = set()
    for phrase in signatures:
        tokens = words(phrase)
        normalized.add(" ".join(tokens))
        vocabulary.update(set(tokens) - STOP)
        if not 2 <= len(tokens) <= 9 or norm(phrase) in {"deep learning", "machine learning", "transformer"}:
            issues.append(f"Invalid signature phrase: {phrase}")
    if len(normalized) < 3:
        issues.append("Supply three distinct signature phrases.")
    communities = set()
    for alias in doc.get("alias_terms", []):
        community = norm(alias.get("community", ""))
        if community:
            communities.add(community)
        tokens = set(words(alias.get("term", ""))) - STOP
        if not community or not tokens or len(tokens & vocabulary) / len(tokens) >= 0.6:
            issues.append(f"Missing or recycled alias vocabulary: {alias}")
    if len(communities) < 2:
        issues.append("Supply aliases from two distinct external communities.")
    queries = [norm(doc.get("query_roles", {}).get(k, "")) for k in ROLES]
    if not all(queries) or len(set(queries)) != len(ROLES):
        issues.append("Provide distinct queries for all four query roles.")
    if not isinstance(doc.get("prior_works"), list):
        issues.append("Declare prior_works explicitly, including an empty search result.")
    for prior in doc.get("prior_works", []):
        pid = prior.get("id", "")
        axes = prior.get("axis_match", {})
        if any(type(axes.get(k)) is not bool for k in AXES):
            issues.append(f"{pid}: each axis requires an explicit JSON boolean.")
        if (not all(populated(prior.get(k)) for k in ("id", "title", "what_they_did"))
                or type(prior.get("year")) is not int
                or prior.get("evidence_level") not in ("abstract_only", "fulltext_method")):
            issues.append(f"{pid}: incomplete prior-work evidence.")
        count = sum(axes.get(k) is True for k in AXES)
        papers.append({**prior, "matched_axes": count, "paper_novelty_level": 5 - count})
        if (count >= 2 or axes.get("core_mechanism") is True) and prior.get("evidence_level") == "abstract_only":
            warnings.append(f"{pid}: inspect the full-text method for this high-overlap candidate.")
        if not substantive(prior.get("what_step_was_missed")):
            issues.append(f"{pid}: specify the missed construction, measurement or regime.")
    delta = doc.get("one_sentence_delta", "")
    contrast = re.search(r"[,，；;]\s*(?:our\b|we\b|this\b|the present\b|本文|我们|本研究|该研究)", delta, re.I)
    if (not delta.startswith(("Unlike ", "不同于")) or not contrast or not substantive(delta)
            or not observable_change(delta[contrast.start():])):
        issues.append("Give an Unlike contrast naming the substantive change and its consequence.")
    worst = min((p["paper_novelty_level"] for p in papers), default=5)
    verdict = "COLLISION_STOP" if worst == 1 else "CONDITIONAL" if worst == 2 or issues else "PASS"
    return {"stage": "F0", "status": "FAIL" if issues or worst == 1 else "PASS", "verdict": verdict,
            "worst_case_novelty_level": worst, "prior_works": papers, "blocking_issues": issues, "warnings": warnings}


def mechanism_audit(doc):
    issues = []
    if doc.get("discipline") not in ("EcoEnv", "EarthHydro", "EconCausal", "CompAI", "BioMed", "SciSci"):
        issues.append("Unknown discipline.")
    premise = doc.get("observation_model_premise", {})
    if premise.get("status") != "n_a_pure_theory" and (
            premise.get("status") != "declared" or not populated(premise.get("sampling_or_ruler_mechanism"), 20)
            or not populated(premise.get("estimand"), 15)):
        issues.append("Declare how observations are sampled and specify the estimand and population.")
    naive = doc.get("naive_baseline_audit", {})
    branch = naive.get("branch")
    if branch != "incremental_known" and (
            branch not in ("confronts_false_premise", "counter_intuitive_minimalism")
            or not all(populated(naive.get(k), 15) for k in ("naive_version", "false_premise_or_belief_evidence"))):
        issues.append("Supply a runnable naive comparison and the violated premise or belief evidence.")
    design = doc.get("falsification_design", {})
    fields = ("load_bearing_variable", "predicted_downstream_metric", "negative_control_intervention", "predicted_direction")
    if not all(populated(design.get(k)) for k in fields):
        issues.append("Name the intermediate, intervention, downstream metric and direction.")
    intermediate, downstream = (" " + norm(design.get(k, "")) + " " for k in fields[:2])
    if intermediate.strip() and downstream.strip() and (intermediate in downstream or downstream in intermediate):
        issues.append("TAUTOLOGICAL_NEGATIVE_CONTROL")
    moves = doc.get("composed_moves")
    notes = doc.get("anti_pattern_mitigations", {})
    if not isinstance(moves, list) or not all(isinstance(m, str) for m in moves):
        issues.append("composed_moves must be a list of move names.")
        moves = []
    triggered = []
    for code, (left, right, remedy) in PAIRS.items():
        if {left, right}.issubset(moves):
            triggered.append(code)
            if not populated(notes.get(code), 25):
                issues.append(f"{code}: {remedy}")
    verdict = "FAIL" if issues else "NO-GO_INCREMENTAL" if branch == "incremental_known" else "PASS"
    return {"stage": "F3", "status": "PASS" if verdict == "PASS" else "FAIL", "verdict": verdict,
            "triggered_anti_patterns": triggered, "blocking_issues": issues}
