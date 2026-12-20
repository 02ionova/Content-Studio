from types import SimpleNamespace
from unittest.mock import Mock

import requests
from langsmith.utils import LangSmithError, LangSmithNotFoundError

import content_studio.tracing as tracing


def test_forbidden_trace_lookup_has_safe_actionable_diagnostic(monkeypatch):
    response = requests.Response()
    response.status_code = 403
    provider_error = requests.HTTPError("private request/key details", response=response)
    error = LangSmithError("private payload")
    error.__cause__ = provider_error
    client = Mock()
    client.read_run.side_effect = error
    monkeypatch.setattr(tracing, "Client", Mock(return_value=client))
    monkeypatch.setattr(tracing, "get_cached_client", Mock(return_value=Mock()))
    result = tracing.lookup_trace("test-run")
    assert result.url is None
    assert "401/403" in result.warning
    assert "LANGSMITH_WORKSPACE_ID" in result.warning
    assert "private" not in result.warning


def test_local_trace_id_is_never_used_as_a_fake_remote_link(monkeypatch):
    client = Mock()
    client.read_run.return_value = SimpleNamespace(url=None)
    monkeypatch.setattr(tracing, "Client", Mock(return_value=client))
    monkeypatch.setattr(tracing, "get_cached_client", Mock(return_value=Mock()))
    assert tracing.lookup_trace("test-run").url is None


def test_trace_lookup_returns_only_confirmed_url(monkeypatch):
    client = Mock()
    client.read_run.return_value = SimpleNamespace(url="https://example.test/confirmed-run")
    monkeypatch.setattr(tracing, "Client", Mock(return_value=client))
    monkeypatch.setattr(tracing, "get_cached_client", Mock(return_value=Mock()))
    result = tracing.lookup_trace("test-run")
    assert result.url == "https://example.test/confirmed-run"
    assert result.warning is None


def test_trace_lookup_waits_for_read_index_without_inventing_a_url(monkeypatch):
    client = Mock()
    client.read_run.side_effect = [
        LangSmithNotFoundError("Not indexed yet"),
        SimpleNamespace(url="https://example.test/confirmed-run"),
    ]
    sleeper = Mock()
    monkeypatch.setattr(tracing, "Client", Mock(return_value=client))
    monkeypatch.setattr(tracing, "get_cached_client", Mock(return_value=Mock()))
    monkeypatch.setattr(tracing, "sleep", sleeper)
    result = tracing.lookup_trace("test-run")
    assert result.url == "https://example.test/confirmed-run"
    assert result.warning is None
    assert client.read_run.call_count == 2
    sleeper.assert_called_once_with(0.5)


def test_trace_lookup_stops_after_bounded_index_wait(monkeypatch):
    client = Mock()
    client.read_run.side_effect = LangSmithNotFoundError("Not indexed")
    sleeper = Mock()
    monkeypatch.setattr(tracing, "Client", Mock(return_value=client))
    monkeypatch.setattr(tracing, "get_cached_client", Mock(return_value=Mock()))
    monkeypatch.setattr(tracing, "sleep", sleeper)
    result = tracing.lookup_trace("test-run")
    assert result.url is None
    assert result.warning
    assert client.read_run.call_count == 4
    assert sleeper.call_count == 3
