"""Stage 2 regression tests: evaluator keyword matching, duplicate correlation, and CONFIRMED-only metrics."""
from pathlib import Path
from aura.agent.analyzer_agent import normalize_rule_type
from aura.evaluation.evaluator import EvaluationEngine
from aura.evidence.correlator import EvidenceCorrelator
from aura.findings.models import (
    AffectedElement,
    AURAFinding,
    FindingCategory,
    FindingEvidence,
    FindingSeverity,
    FindingSource,
    FindingVerificationStatus,
)


def _finding(
    fid: str,
    *,
    source: FindingSource = FindingSource.AI,
    category: FindingCategory = FindingCategory.UX,
    rule: str = "bad_visual_hierarchy",
    target: str = "#target",
    title: str = "Sample finding",
    description: str = "",
    status: FindingVerificationStatus = FindingVerificationStatus.CONFIRMED,
    resolved_target=None,
) -> AURAFinding:
    return AURAFinding(
        id=fid,
        source=source,
        sources=[source.value],
        category=category,
        severity=FindingSeverity.HIGH,
        title=title,
        description=description or title,
        observation=description or title,
        confidence=0.9,
        verification_status=status,
        evidence=FindingEvidence(types=["DOM"], description="test", sources=[source.value]),
        affected_element=AffectedElement(selector=target),
        recommendation="Fix",
        raw_rule=rule,
        normalized_rule=rule,
        resolved_target=resolved_target,
    )


def test_generic_keywords_in_prose_do_not_match_unrelated_gt():
    cases = [
        ("ACCESSIBILITY", "color-contrast", "button_name", "Button label has poor contrast with icon"),
        ("RESPONSIVENESS", "horizontal_overflow", "poor_spacing_consistency", "Card text has minor overflow inside badge"),
        ("UX", "bad_navigation", "poor_grouping", "Navigation area spacing feels tight"),
        ("UX", "broken_menu", "bad_visual_hierarchy", "Menu spacing is slightly cramped"),
        ("RUNTIME", "application_runtime_exception", "application_console_error", "Console logged an exception string"),
        ("UI", "inconsistent_components", "weak_primary_cta", "Inconsistent call-to-action emphasis"),
        ("UX", "bad_navigation", "poor_alignment", "Buttons have slight visual overlap"),
    ]
    for cat, gt_rule, cand_rule, prose in cases:
        gt = {"ground_truth_id": "GT-X", "category": cat, "normalized_rule": gt_rule, "rule": gt_rule, "target": "#el"}
        f = _finding("F-1", category=FindingCategory(cat), rule=cand_rule, target="#el", title=prose, description=prose)
        matched, _, reason = EvaluationEngine._is_defect_match(gt, f)
        assert not matched, f"Generic keyword in '{prose}' should not match GT '{gt_rule}': {reason}"


def test_cross_category_and_semantic_rule_correlation():
    f_rt = _finding("RT-1", source=FindingSource.RUNTIME, category=FindingCategory.INTERACTION, rule="interaction_failure", target="#btn")
    f_ai = _finding("AI-1", source=FindingSource.AI, category=FindingCategory.UX, rule="interaction_failure", target="#btn")
    merged = EvidenceCorrelator.correlate_and_deduplicate([f_rt, f_ai])
    assert len(merged) == 1
    assert "Runtime" in merged[0].sources and "AI" in merged[0].sources

    f_axe_lbl = _finding("AXE-1", source=FindingSource.AXE, category=FindingCategory.ACCESSIBILITY, rule="label", target="#inp")
    f_ai_lbl = _finding("AI-2", source=FindingSource.AI, category=FindingCategory.UX, rule="missing_label", target="#inp")
    merged_lbl = EvidenceCorrelator.correlate_and_deduplicate([f_axe_lbl, f_ai_lbl])
    assert len(merged_lbl) == 1
    assert merged_lbl[0].normalized_rule == "missing_label"

    assert normalize_rule_type("broken_links") == "bad_links"
    f_link1 = _finding("AXE-2", source=FindingSource.AXE, category=FindingCategory.ACCESSIBILITY, rule="bad_links", target="#lnk")
    f_link2 = _finding("AI-3", source=FindingSource.AI, category=FindingCategory.UX, rule="broken_links", target="#lnk")
    assert len(EvidenceCorrelator.correlate_and_deduplicate([f_link1, f_link2])) == 1


def test_child_vs_container_correlation_via_resolved_target_keeps_distinct_rules_separate():
    parent = _finding("AI-1", category=FindingCategory.UX, rule="confusing_form", target="#ux-confusing-form")
    child_same = _finding(
        "AI-2", category=FindingCategory.UX, rule="confusing_form", target="button[type='reset']",
        resolved_target={"match_count": 1, "elements": [{"id_chain": ["ux-confusing-form"]}]},
    )
    child_other_rule = _finding(
        "AI-3", category=FindingCategory.UI, rule="weak_primary_cta", target="button[type='reset']",
        resolved_target={"match_count": 1, "elements": [{"id_chain": ["ux-confusing-form"]}]},
    )
    out = EvidenceCorrelator.correlate_and_deduplicate([parent, child_same, child_other_rule])
    assert len(out) == 2
    assert {f.normalized_rule for f in out} == {"confusing_form", "weak_primary_cta"}


def test_browser_network_console_echo_merges_but_distinct_console_errors_stay_separate():
    net = _finding("RT-NET", source=FindingSource.RUNTIME, category=FindingCategory.RUNTIME, rule="application_network_failure", target="http://127.0.0.1:8999/api/x")
    echo = _finding("RT-ECHO", source=FindingSource.RUNTIME, category=FindingCategory.RUNTIME, rule="application_console_error", target="window", description="Failed to load resource: the server responded with a status of 404 (File not found)")
    c1 = _finding("RT-C1", source=FindingSource.RUNTIME, category=FindingCategory.RUNTIME, rule="application_console_error", target="window", description="App init error A")
    c2 = _finding("RT-C2", source=FindingSource.RUNTIME, category=FindingCategory.RUNTIME, rule="application_console_error", target="window", description="App init error B")
    out = EvidenceCorrelator.correlate_and_deduplicate([net, echo, c1, c2])
    assert len(out) == 3
    assert sum(1 for f in out if f.normalized_rule == "application_console_error") == 2


def test_confirmed_only_reported_alongside_primary_confirmed_plus_likely():
    site_dir = Path("test_lab/01_accessibility_suite")
    f_conf = _finding("F-1", source=FindingSource.AXE, category=FindingCategory.ACCESSIBILITY, rule="image-alt", target="#a11y-missing-alt", status=FindingVerificationStatus.CONFIRMED)
    f_likely = _finding("F-2", source=FindingSource.AI, category=FindingCategory.ACCESSIBILITY, rule="bad_links", target="#a11y-bad-link", status=FindingVerificationStatus.LIKELY)
    res = EvaluationEngine.evaluate(site_dir, [f_conf, f_likely])
    assert res["true_positives"] == 2 and res["false_negatives"] == 4
    assert res["true_positives"] + res["false_negatives"] == res["expected_count"]
    co = res["confirmed_only"]
    assert co["true_positives"] == 1 and co["false_negatives"] == 5
    assert co["true_positives"] + co["false_negatives"] == co["expected_count"]
