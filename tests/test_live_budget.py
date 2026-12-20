from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scripts.verify_live import BudgetedResponses, SpendLedger


def test_qa_budget_persists_failed_request_reservations(tmp_path):
    ledger_path = tmp_path / "spend.json"
    transport = Mock()
    transport.create.side_effect = TimeoutError("private API details")
    ledger = SpendLedger(ledger_path)
    ledger.data["api_ceiling_usd"] = 0.8
    responses = BudgetedResponses(transport, ledger)
    kwargs = {"model": "gpt-5.4-mini", "max_output_tokens": 6000, "max_tool_calls": 5}
    with pytest.raises(TimeoutError):
        responses.create(**kwargs)
    restored = SpendLedger(ledger_path)
    responses = BudgetedResponses(transport, restored)
    with pytest.raises(ValueError, match="budget exhausted"):
        responses.create(**kwargs)
    assert transport.create.call_count == 1
    assert restored.data["calls"][0]["status"] == "reserved"


def test_qa_refuses_an_unpriced_model_before_network_access(tmp_path):
    transport = Mock()
    responses = BudgetedResponses(transport, SpendLedger(tmp_path / "spend.json"))
    with pytest.raises(ValueError, match="only supports"):
        responses.parse(model="unpriced-model", max_output_tokens=6000)
    transport.parse.assert_not_called()


def test_qa_usage_accounting_keeps_search_charges_and_a_safety_margin(tmp_path):
    ledger = SpendLedger(tmp_path / "spend.json")
    entry = ledger.reserve({"model": "gpt-5.4-mini", "max_output_tokens": 6000})
    reserve = entry["charged_upper_estimate_usd"]
    ledger.complete(
        entry,
        SimpleNamespace(
            usage=SimpleNamespace(input_tokens=1000, output_tokens=1000),
            output=[SimpleNamespace(type="web_search_call")],
        ),
    )
    restored = SpendLedger(ledger.path)
    call = restored.data["calls"][0]
    assert call["web_search_calls"] == 1
    assert call["charged_upper_estimate_usd"] >= 0.02
    assert call["charged_upper_estimate_usd"] < reserve
    assert call["status"] == "completed"


def test_server_error_retry_requires_its_own_budget_reservation(tmp_path, monkeypatch):
    import httpx
    from openai import InternalServerError

    import scripts.verify_live as qa

    response = httpx.Response(500, request=httpx.Request("POST", "https://api.openai.com"))
    transport = Mock()
    transport.parse.side_effect = [
        InternalServerError("server error", response=response, body=None),
        SimpleNamespace(
            usage=SimpleNamespace(input_tokens=1000, output_tokens=1000),
            output=[],
            model_dump_json=lambda **kwargs: "{}",
        ),
    ]
    monkeypatch.setattr(qa, "ROOT", tmp_path)
    ledger = SpendLedger(tmp_path / "spend.json")
    responses = BudgetedResponses(transport, ledger)
    responses.parse(model="gpt-5.4-mini", max_output_tokens=6000)
    assert transport.parse.call_count == 2
    assert len(ledger.data["calls"]) == 2
    assert ledger.data["calls"][0]["http_status"] == 500
    assert ledger.data["calls"][0]["charged_upper_estimate_usd"] > 0.6
    assert ledger.data["calls"][1]["status"] == "completed"
