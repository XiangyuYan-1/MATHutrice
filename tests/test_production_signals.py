import asyncio
import logging
from types import SimpleNamespace
from contextlib import contextmanager

import pytest
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from mathutrice import app
from mathutrice.fonctions_python import chatbot


POSTHOG_SETTINGS = (
    "POSTHOG_PROJECT_TOKEN",
    "POSTHOG_HOST",
    "POSTHOG_ENVIRONMENT",
)


def _set_posthog(monkeypatch, **settings):
    for name in POSTHOG_SETTINGS:
        monkeypatch.setenv(name, settings.get(name, ""))


def test_production_signals_are_off_when_every_setting_is_unset(monkeypatch):
    _set_posthog(monkeypatch)

    assert app.start_production_signals() == (None, None, None)


@pytest.mark.parametrize(
    ("settings", "missing"),
    [
        ({"POSTHOG_PROJECT_TOKEN": "phc_test"}, "POSTHOG_HOST missing"),
        ({"POSTHOG_HOST": "https://eu.i.posthog.com"}, "POSTHOG_PROJECT_TOKEN missing"),
        ({"POSTHOG_ENVIRONMENT": "test"}, "POSTHOG_PROJECT_TOKEN missing"),
    ],
)
def test_partial_production_signal_settings_refuse_to_start(
    monkeypatch, settings, missing
):
    _set_posthog(monkeypatch, **settings)

    with pytest.raises(ValueError, match=f"^{missing}$"):
        app.start_production_signals()


def test_a_caught_chat_failure_is_reported_before_the_answer(monkeypatch):
    failure = RuntimeError("provider failed")

    class FailingCompletions:
        def create(self, **kwargs):
            raise failure

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(completions=FailingCompletions())
    )
    monkeypatch.setattr(chatbot, "client", fake_client)
    reported = []

    answer = "".join(
        chatbot.chat_stream_with_history(
            [{"role": "user", "content": "bonjour"}],
            report_failure=reported.append,
        )
    )

    assert answer == "Erreur: provider failed"
    assert reported == [failure]


def test_cleanup_reports_under_its_own_process_identity(monkeypatch):
    events = []
    failure = RuntimeError("cleanup failed")
    client = SimpleNamespace(capture_exception=lambda exc: events.append(("error", exc)))

    @contextmanager
    def fake_context(*, client):
        events.append(("context", client))
        yield

    def fail_cleanup():
        events.append(("cleanup",))
        raise failure

    monkeypatch.setattr(app.posthog, "new_context", fake_context)
    monkeypatch.setattr(
        app.posthog,
        "identify_context",
        lambda identity: events.append(("identity", identity)),
    )
    monkeypatch.setattr(app, "delete_old_conversations", fail_cleanup)

    with pytest.raises(RuntimeError, match="cleanup failed"):
        app.cleanup_old_conversations(client)

    assert events == [
        ("context", client),
        ("identity", "mathutrice-cleanup"),
        ("cleanup",),
        ("error", failure),
    ]


def test_request_log_uses_route_template_and_excludes_query(caplog):
    request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(posthog_client=None)),
        session={},
        scope={"route": SimpleNamespace(path="/session/evaluation")},
        method="POST",
        url=SimpleNamespace(path="/session/evaluation", query="answer=secret"),
    )

    async def respond(request):
        return JSONResponse({"ok": True})

    with caplog.at_level(logging.INFO, logger="mathutrice.requests"):
        response = asyncio.run(app.posthog_context(request, respond))

    assert response.status_code == 200
    assert "POST /session/evaluation 200" in caplog.text
    assert "secret" not in caplog.text


def test_request_log_counts_uncaught_failure(caplog):
    request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(posthog_client=None)),
        session={},
        scope={"route": SimpleNamespace(path="/session/evaluation")},
        method="POST",
    )

    async def fail(request):
        raise RuntimeError("private answer")

    with caplog.at_level(logging.INFO, logger="mathutrice.requests"):
        with pytest.raises(RuntimeError, match="private answer"):
            asyncio.run(app.posthog_context(request, fail))

    assert "POST /session/evaluation 500" in caplog.text
    assert "private answer" not in caplog.text


def test_real_router_exposes_its_template_to_request_logging(caplog):
    with caplog.at_level(logging.INFO, logger="mathutrice.requests"):
        response = TestClient(app.app).post(
            "/session/evaluation?answer=secret",
            json={"notion_key": "algebra", "n_questions": 10},
        )

    assert response.status_code == 401
    assert "POST /session/evaluation 401" in caplog.text
    assert "secret" not in caplog.text
