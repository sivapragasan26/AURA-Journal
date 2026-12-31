"""Stage 3 regression tests: live target-resolution ordering before correlation and real-LLM readiness."""
from pathlib import Path
from aura.agents.orchestrator import AURAOrchestrator
from aura.evaluation.evaluator import EvaluationEngine
from aura.findings.aggregation import FindingsAggregator
from aura.models.findings import (
    CandidateFinding,
    RuntimeTelemetry,
    VerificationResult,
    VerificationStatus,
    VerifiedFinding,
)


def _vf(cid: str, category: str, rule: str, selector: str, title: str) -> VerifiedFinding:
    cand = CandidateFinding(
        id=cid,
        candidate_id=cid,
        category=category,
        rule_type=rule,
        normalized_rule=rule,
        title=title,
        description=title,
        observation=title,
        severity="HIGH",
        confidence=0.9,
        affected_element={"selector": selector},
        evidence={"type": "dom", "description": "test"},
        recommendation="Fix",
    )
    ver = VerificationResult(
        issue_id=cid,
        candidate_id=cid,
        status=VerificationStatus.LIKELY,
        confidence=0.8,
        evidence_ids=["DOM-1"],
        evidence_sources=["DOM"],
    )
    return VerifiedFinding(candidate=cand, verification=ver)


def test_target_resolver_runs_before_correlation_and_merges_child_into_container():
    call_order = []

    def fake_resolver(findings):
        call_order.append(("resolve", len(findings)))
        for f in findings:
            sel = f.raw_target or (f.affected_element.selector if f.affected_element else "")
            if sel == "button[type='reset']":
                f.resolved_target = {"match_count": 1, "elements": [{"id_chain": ["ux-confusing-form"]}]}
            elif sel == "#ux-confusing-form":
                f.resolved_target = {"match_count": 1, "elements": [{"id_chain": ["ux-confusing-form"]}]}

    vfs = [
        _vf("AI-001", "UX", "confusing_form", "#ux-confusing-form", "Confusing form layout"),
        _vf("AI-002", "UX", "confusing_form", "button[type='reset']", "Reset button styled as submit"),
        _vf("AI-003", "UI", "weak_primary_cta", "button[type='reset']", "Weak primary CTA"),
    ]
    tel = RuntimeTelemetry(url="http://127.0.0.1:8999/02_ui_ux_suite/")
    agg = FindingsAggregator.aggregate(vfs, [], [], tel, target_resolver=fake_resolver)
    assert call_order == [("resolve", 3)]
    assert len(agg.all_active_findings) == 2
    assert {f.normalized_rule for f in agg.all_active_findings} == {"confusing_form", "weak_primary_cta"}


def test_orchestrator_resolves_targets_once_before_evaluation(monkeypatch):
    orch = AURAOrchestrator()
    calls = []

    class FakeLiveAgent:
        def resolve_finding_targets(self, findings):
            calls.append(len(findings))
            for f in findings:
                if f.raw_target == "button[type='reset']":
                    f.resolved_target = {"match_count": 1, "elements": [{"id_chain": ["ux-confusing-form"]}]}

    monkeypatch.setattr(orch.ux_ui_agent, "analyze", lambda **kwargs: [])
    tel = RuntimeTelemetry(url="http://127.0.0.1:8999/02_ui_ux_suite/", viewport={"width": 1440, "height": 900})
    report = orch._analyze_collected(
        audit_id="AURA-TEST-STAGE3",
        url="http://127.0.0.1:8999/02_ui_ux_suite/",
        viewport={"width": 1440, "height": 900},
        start_time=0.0,
        dom_summary={"total_elements": 1, "all_elements": []},
        a11y_violations=[],
        telemetry=tel,
        screenshot_path=None,
        interaction_log=[],
        mode="external",
        site_dir=None,
        skip_ai=True,
        preflight_result=None,
        fallback_context=None,
        live_agent=FakeLiveAgent(),
        enable_targeted_interactions=False,
    )
    assert len(calls) == 1
    assert report["evaluation"]["ground_truth_available"] is False


def test_not_evaluable_provider_failure_never_scored_as_false_negatives():
    site_dir = Path("test_lab/02_ui_ux_suite")
    res = EvaluationEngine.evaluate(site_dir, [], provider_failed=True, ai_status="RATE_LIMITED")
    assert res["benchmark_ai_status"] == "NOT_EVALUABLE"
    assert res["true_positives"] is None
    assert res["false_negatives"] is None
    assert res["precision"] is None and res["recall"] is None and res["f1_score"] is None
