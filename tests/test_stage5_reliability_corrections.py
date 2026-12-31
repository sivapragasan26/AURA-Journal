"""Stage 5 regression tests: sibling target identity, interaction-rule attribution, visual contradiction, and scoping."""
from aura.evidence.correlator import EvidenceCorrelator, normalize_target_selector
from aura.findings.aggregation import FindingsAggregator
from aura.findings.models import (
    AffectedElement,
    AURAFinding,
    FindingCategory,
    FindingEvidence,
    FindingSeverity,
    FindingSource,
    FindingVerificationStatus,
)
from aura.models.findings import CandidateFinding, RuntimeTelemetry, VerificationStatus
from aura.verification.verifier import FindingVerifier


def _cand_finding(fid: str, selector: str, rule: str = "non_responsive_control") -> AURAFinding:
    return AURAFinding(
        id=fid,
        source=FindingSource.AI,
        sources=["AI"],
        category=FindingCategory.INTERACTION,
        severity=FindingSeverity.MEDIUM,
        title=f"Finding on {selector}",
        description="desc",
        observation="obs",
        confidence=0.9,
        verification_status=FindingVerificationStatus.CONFIRMED,
        evidence=FindingEvidence(types=["INTERACTION"], description="test", sources=["AI"]),
        affected_element=AffectedElement(selector=selector),
        recommendation="Fix",
        raw_rule=rule,
        normalized_rule=rule,
    )


def test_sibling_buttons_and_links_preserve_distinct_identity():
    b1 = normalize_target_selector("#ui-inconsistent-components > button:nth-of-type(1)")
    b2 = normalize_target_selector("#ui-inconsistent-components > button:nth-of-type(2)")
    assert b1 != b2
    assert b1 == "#ui-inconsistent-components > button:nth-of-type(1)"
    assert b2 == "#ui-inconsistent-components > button:nth-of-type(2)"

    a1 = normalize_target_selector("#mixed-bad-nav > a:nth-of-type(1)")
    a2 = normalize_target_selector("#mixed-bad-nav > a:nth-of-type(2)")
    assert a1 != a2

    out = EvidenceCorrelator.correlate_and_deduplicate([
        _cand_finding("AI-1", "#ui-inconsistent-components > button:nth-of-type(1)"),
        _cand_finding("AI-2", "#ui-inconsistent-components > button:nth-of-type(2)"),
        _cand_finding("AI-3", "#mixed-bad-nav > a:nth-of-type(1)"),
        _cand_finding("AI-4", "#mixed-bad-nav > a:nth-of-type(2)"),
    ])
    assert len(out) == 4
    # Equivalent selectors for the same element still normalize identically
    assert normalize_target_selector("header > div > img#logo") == "#logo"


def test_interaction_outcome_attribution_and_scoping():
    log = [
        {"status": "executed", "action": "click", "element_selector": "#nav > a", "element_tag": "a", "element_href": "javascript:void(0)", "target_text": "Overview", "dom_changed": False, "url_changed": False},
        {"status": "executed", "action": "click", "element_selector": "#form > input", "element_tag": "input", "element_type": "reset", "form_populated": True, "target_text": "Submit Form", "dom_changed": False, "url_changed": False},
        {"status": "executed", "action": "click", "element_selector": "#nav-menu > button", "element_tag": "button", "aria_haspopup": "true", "target_text": "Settings", "dom_changed": False, "url_changed": False},
        {"status": "executed", "action": "click", "element_selector": "#menu-box > button", "element_tag": "button", "target_text": "Options", "dom_changed": False, "url_changed": False},
        {"status": "executed", "action": "click", "element_selector": "#dead-btn", "element_tag": "button", "target_text": "Generate Report", "dom_changed": False, "url_changed": False},
        # Empty / populated legitimate resets and unknown form state -> skipped:
        {"status": "executed", "action": "click", "element_selector": "#empty-reset", "element_tag": "input", "element_type": "reset", "form_populated": False, "target_text": "Reset Fields", "dom_changed": False, "url_changed": False},
        {"status": "executed", "action": "click", "element_selector": "#pop-reset", "element_tag": "input", "element_type": "reset", "form_populated": True, "target_text": "Reset Fields", "dom_changed": True, "url_changed": False},
        {"status": "executed", "action": "click", "element_selector": "#unknown-reset", "element_tag": "input", "element_type": "reset", "form_populated": None, "target_text": "Submit Form", "dom_changed": False, "url_changed": False},
        # Inconclusive / untested / working controls should NOT emit findings:
        {"status": "executed", "action": "click", "element_selector": "#valid-dl", "element_tag": "a", "element_href": "/files/report.pdf", "target_text": "Download PDF", "dom_changed": False, "url_changed": False},
        {"status": "blocked", "action": "click", "element_selector": "#delete-btn", "element_tag": "button", "target_text": "Delete", "dom_changed": False, "url_changed": False},
        {"status": "executed", "action": "click", "element_selector": "#working-btn", "element_tag": "button", "target_text": "Save", "dom_changed": True, "url_changed": False},
        {"status": "executed", "action": "click", "element_selector": "#text-inp", "element_tag": "input", "element_type": "text", "target_text": "", "dom_changed": False, "url_changed": False},
    ]
    out = FindingsAggregator.convert_interaction_outcomes(log)
    assert [(f.raw_rule, f.affected_element.selector) for f in out] == [
        ("bad_navigation", "#nav > a"),
        ("confusing_form", "#form > input"),
        ("broken_menu", "#nav-menu > button"),
        ("non_responsive_control", "#menu-box > button"),
        ("non_responsive_control", "#dead-btn"),
    ]


def test_shared_navigation_container_aggregates_broken_links_without_merging_unrelated_controls():
    f_l1 = _cand_finding("AI-1", "#nav-bad-links > a:nth-of-type(1)", rule="bad_navigation")
    f_l2 = _cand_finding("AI-2", "#nav-bad-links > a:nth-of-type(2)", rule="bad_navigation")
    f_menu = _cand_finding("AI-3", "#nav-bad-links > button:nth-of-type(1)", rule="broken_menu")
    out = EvidenceCorrelator.correlate_and_deduplicate([f_l1, f_l2, f_menu])
    assert len(out) == 2
    nav_f = next(f for f in out if f.normalized_rule == "bad_navigation")
    assert nav_f.canonical_target == "#nav-bad-links"
    menu_f = next(f for f in out if f.normalized_rule == "broken_menu")
    assert menu_f.canonical_target == "#nav-bad-links > button:nth-of-type(1)"


def test_visible_dropdown_toggle_not_contradicted_while_genuine_absence_still_rejects():
    dom = {
        "all_elements": [
            {"tag": "button", "id": "menu-btn", "selector": "#nav-broken-menu > button", "text": "Settings ▾", "visible": True, "bounding_box": {"x": 100, "y": 20, "width": 90, "height": 32}},
            {"tag": "section", "id": "hero", "selector": "#hero", "text": "Welcome", "visible": True, "bounding_box": {"x": 0, "y": 60, "width": 1200, "height": 300}},
        ]
    }
    tel = RuntimeTelemetry(url="http://x.test/", dom_summary={"has_horizontal_overflow": False})
    dropdown_cand = CandidateFinding(
        id="AI-001", candidate_id="AI-001", category="INTERACTION", rule_type="non_responsive_control",
        normalized_rule="non_responsive_control", title="Settings ▾ dropdown menu is not visible when clicked",
        description="Clicking the Settings ▾ dropdown toggle leaves the submenu hidden.",
        observation="Submenu does not appear after click.", severity="HIGH", confidence=0.95,
        affected_element={"selector": "#nav-broken-menu > button", "tag": "button", "text": "Settings ▾"},
        evidence={"type": "interaction", "description": "no DOM change"}, recommendation="Fix menu toggle",
    )
    absent_cand = CandidateFinding(
        id="AI-002", candidate_id="AI-002", category="UX", rule_type="discoverability_problem",
        normalized_rule="discoverability_problem", title="Hero section is missing from the page",
        description="The hero section is not rendered.", observation="Missing hero.", severity="HIGH", confidence=0.9,
        affected_element={"selector": "#hero", "tag": "section", "text": "Welcome"},
        evidence={"type": "visual", "description": "not visible"}, recommendation="Restore hero",
    )
    log = [{"status": "executed", "action": "click", "element_selector": "#nav-broken-menu > button", "element_id_chain": ["nav-broken-menu"], "dom_changed": False, "url_changed": False, "errors_after_action": []}]
    active, rejected = FindingVerifier().verify_findings([dropdown_cand, absent_cand], dom, [], tel, interaction_log=log)
    assert len(active) == 1 and active[0].candidate.id == "AI-001"
    assert active[0].verification.status == VerificationStatus.CONFIRMED
    assert len(rejected) == 1 and rejected[0].candidate.id == "AI-002"
    assert rejected[0].verification.rejection_reason == "Visual evidence contradicts the AI observation."
