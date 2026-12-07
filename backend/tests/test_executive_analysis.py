from app.services import executive_analysis
from app.services.executive_analysis import optimize_context, validate_analysis
from decimal import Decimal
import json


def test_report_context_schema_and_dedicated_model_request(monkeypatch, tmp_path):
    exact = Decimal("12345678901234567890.123400")
    encoded = json.dumps({"nested": [exact]}, default=executive_analysis._context_json_default)
    assert json.loads(encoded) == {"nested": ["12345678901234567890.123400"]}
    cash = {"id": "cash:2026-12-02:ERP", "value": {
        name: {"scenario": name, "minimum_balance": value,
               "receivable_schedule": {"nearest": [{"amount": 3}]}}
        for name, value in (("confirmed", 1), ("base", -2), ("investment", -3))
    }}
    context = {"context_id": "ctx", "evidence": {
        "cash_flow": cash,
        "external_environment": {"id":"external", "value":{"impacts":{"cash_flow_with_fx":{"base":{},"confirmed":{}}}}},
        "inventory": {"id":"inventory", "value":[{"scenarios":{"confirmed":{},"all_planned":{}}}]},
    }}
    optimized = optimize_context(context)
    assert set(optimized["evidence"]["cash_flow"]["value"]) == {"confirmed", "base", "investment"}
    assert "shared_schedules" in optimized["evidence"]["cash_flow"]
    response = {
        "executive_summary": {"current_situation":"s", "key_kpis":[{"name":"revenue","value":"123","unit":"KRW","status":"observed","evidence_ids":[cash["id"]]}],
                              "priority_issue_ids":["i1"], "decisions_for_ceo":["d"],
                              "evidence_ids":[cash["id"]]},
        "key_issues": [{"issue_id":"i1","title":"issue","importance":"high",
                        "facts":["fact"],"confirmed_causes":[],"hypotheses":[],
                        "expected_impact":"impact","response_timing":"now",
                        "recommended_action":"act","evidence_ids":[cash["id"]]}],
        "domain_diagnostics": [{"domain":"finance","status":"watch","finding":"review","evidence_ids":[cash["id"]]}],
        "strategy_alternatives": [{"decision":"d","alternatives":["a","b"],"comparison":["c1","c2"],"recommendation":"a","conditions":[],"evidence_ids":[cash["id"]]}],
        "integrated_analysis": {"internal_external_links":["link"],"impact_paths":["path"],
                                "conditions":[],"uncertainty":"u","evidence_ids":[cash["id"]]},
        "outlook": [{"type":"risk","title":"risk","relevance":"r","scenario_refs":["cash_flow.base","inventory.all_planned"],
                     "monitoring_signals":["signal"],"impact_path":"path",
                     "conditions_and_uncertainty":"u","evidence_ids":[cash["id"]]}],
        "strategies": [{"strategy_id":"s1","name":"n","problem":"p","issue_ids":["i1"],"actions":["a"],
                        "department":"d","priority":"high","timing":"t","effects":"e",
                        "costs_constraints":"c","interactions":"i","metrics":["m"],
                        "simulation_needed":False,"ceo_decision":"approve","evidence_ids":[cash["id"]]}],
        "evidence_and_limits": {"key_evidence":["k"],"limitations":["l"],
                                "additional_data":["d"],"evidence_ids":[cash["id"]]},
    }
    result = validate_analysis(response, context)
    assert set(result) == {"executive_summary", "key_issues", "domain_diagnostics", "strategy_alternatives",
                           "integrated_analysis", "outlook", "strategies", "evidence_and_limits"}
    assert result["strategies"][0]["issue_ids"] == ["i1"]
    assert executive_analysis._normalize_scenario_references(
        ["all_planned"], {"cash_flow.confirmed", "inventory.all_planned"})[0] == ["inventory.all_planned"]
    resolved, audit = executive_analysis._normalize_scenario_references(
        ["confirmed"], {"cash_flow.confirmed", "inventory.confirmed"},
        [cash["id"]], context)
    assert resolved == ["cash_flow.confirmed"] and audit[0]["result"] == "normalized"
    try:
        executive_analysis._normalize_scenario_references(
            ["confirmed"], {"cash_flow.confirmed", "inventory.confirmed"})
        assert False, "ambiguous unqualified references must be rejected"
    except ValueError as exc:
        assert "ambiguous or unknown" in str(exc)
    broken = {**response, "outlook":[{**response["outlook"][0], "scenario_refs":["not_a_scenario"]}]}
    try:
        validate_analysis(broken, context)
        assert False, "unknown qualified scenario must be rejected"
    except ValueError as exc:
        assert "ambiguous or unknown" in str(exc)

    monkeypatch.setattr(executive_analysis.llm_provider, "LLM_API_KEY", "configured-for-test")
    monkeypatch.setattr(executive_analysis.llm_provider, "LLM_BASE_URL", "https://llm.example/v1")
    monkeypatch.setattr(executive_analysis.llm_provider, "LLM_MODEL", "")
    request = executive_analysis._report_request("{}", "system")
    assert executive_analysis._report_llm_configured()
    assert request["model"] == "gpt-6.2-sol"
    assert request["reasoning_effort"] == "medium"
    assert request["max_completion_tokens"] == 16_384
    assert not {"temperature", "top_p", "logprobs", "top_logprobs"} & request.keys()
    assert request["response_format"]["type"] == "json_schema"
    assert request["response_format"]["json_schema"]["strict"] is True
    assert request["response_format"]["json_schema"]["schema"] == executive_analysis.ExecutiveAnalysis.model_json_schema()
    monkeypatch.setattr(executive_analysis, "__file__", str(tmp_path / "app/services/executive_analysis.py"))
    (tmp_path / "app/services").mkdir(parents=True)
    input_json = json.dumps(optimize_context(context), ensure_ascii=False, sort_keys=True,
                            separators=(",", ":"), default=executive_analysis._context_json_default)
    digest = executive_analysis._context_hash(context, input_json)
    archived_path = executive_analysis._archive_response(7, digest, {"usage":{"prompt_tokens":11},"choices":[{"finish_reason":"stop"}]}, json.dumps(response), 123)
    revalidated = executive_analysis.revalidate_archived_response(7, digest, context)
    assert revalidated == result
    archived = json.loads(archived_path.read_text(encoding="utf-8"))
    assert archived["usage"]["prompt_tokens"] == 11
    assert archived["finish_reason"] == "stop"
    assert executive_analysis.REPORT_TIMEOUT_SEC == 300
