import asyncio
from types import SimpleNamespace

from mathutrice import app
from fastapi.responses import JSONResponse


class FakeSession:
    def exec(self, statement):
        return SimpleNamespace(first=lambda: "student-sso-id")


def test_evaluation_route_caps_questions_and_shares_deadline(monkeypatch):
    deadline = object()
    monkeypatch.setattr(app, "LLMDeadline", lambda client, model: deadline)
    monkeypatch.setattr(
        app,
        "build_notion_data_with_scores",
        lambda notion_key, sso_id, session: {"notion_nom": "Algebra"},
    )

    calls = []

    def fake_generate_mixed_test(**kwargs):
        calls.append(kwargs)
        count = kwargs["n_qcm"] + kwargs["n_qro"] + kwargs["n_steps"]
        return [
            {
                "competence_cible": {"code": f"{kwargs['niveau']}-{index}"},
                "type": "qcm",
            }
            for index in range(count)
        ]

    monkeypatch.setattr(app, "generate_mixed_test", fake_generate_mixed_test)
    request = SimpleNamespace(session={"user": {"email": "eleve@epf.fr"}})

    response = asyncio.run(
        app.evaluation_endpoint(
            request,
            app.EvaluationRequest(notion_key="algebra", n_questions=50),
            FakeSession(),
        )
    )

    assert response["ok"] is True
    assert response["n_questions"] == 20
    assert len(response["questions"]) == 20
    assert len(calls) == 3
    assert sum(
        call["n_qcm"] + call["n_qro"] + call["n_steps"] for call in calls
    ) == 20
    assert all(call["deadline"] is deadline for call in calls)


def test_evaluation_failure_is_reported_with_request_context(monkeypatch):
    failure = RuntimeError("question generation failed")
    reported = []

    def fail_generation(**kwargs):
        raise failure

    monkeypatch.setattr(app, "generate_mixed_test", fail_generation)
    monkeypatch.setattr(
        app,
        "build_notion_data_with_scores",
        lambda notion_key, sso_id, session: {"notion_nom": "Algebra"},
    )
    monkeypatch.setattr(app, "LLMDeadline", lambda client, model: object())
    client = SimpleNamespace(capture_exception=reported.append)
    request = SimpleNamespace(
        session={"user": {"email": "eleve@epf.fr"}},
        app=SimpleNamespace(state=SimpleNamespace(posthog_client=client)),
    )

    response = asyncio.run(
        app.evaluation_endpoint(
            request,
            app.EvaluationRequest(notion_key="algebra", n_questions=10),
            FakeSession(),
        )
    )

    assert isinstance(response, JSONResponse)
    assert response.status_code == 500
    assert reported == [failure]
