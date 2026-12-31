import json

import httpx
import pytest

from backend.app import ai_analysis as ai


@pytest.fixture
def facts():

    return [
        ai.EvidenceFact(
            fact_id="F1",
            statement="CRM is unavailable in the simulation.",
        ),
        ai.EvidenceFact(
            fact_id="F2",
            statement="Customer backup failed recovery verification.",
        ),
        ai.EvidenceFact(
            fact_id="F3",
            statement="Job Dispatch became unavailable.",
        ),
    ]


@pytest.fixture
def valid_output():

    return {
        "summary": {
            "text": "CRM failure affects business continuity.",
            "evidence_ids": ["F1", "F3"],
        },
        "findings": [
            {
                "text": "The backup failed verification.",
                "evidence_ids": ["F2"],
            },
        ],
        "recommendations": [
            {
                "priority": "high",
                "action": "Investigate and correct backup validation failures.",
                "evidence_ids": ["F2", "F3"],
            },
        ],
    }


def mock_response(monkeypatch, output):

    monkeypatch.setattr(
        ai,
        "_request_ollama",
        lambda payload: {
            "done": True,
            "done_reason": "stop",
            "message": {
                "content": json.dumps(output),
            },
        },
    )


def test_ai_disabled(monkeypatch, facts):

    monkeypatch.delenv(
        "EXITDRILL_AI_ENABLED",
        raising=False,
    )

    with pytest.raises(ai.AIAnalysisError) as error:
        ai.generate_analysis(facts)

    assert error.value.status_code == 503


def test_valid_analysis(
    monkeypatch,
    facts,
    valid_output,
):

    monkeypatch.setenv("EXITDRILL_AI_ENABLED", "1")

    mock_response(monkeypatch, valid_output)

    result = ai.generate_analysis(facts)

    assert isinstance(result, ai.AIAnalysis)

    assert result.recommendations[0].priority == "high"

    assert result.summary.evidence_ids == ["F1", "F3"]


def test_unknown_evidence_rejected(
    monkeypatch,
    facts,
    valid_output,
):

    monkeypatch.setenv("EXITDRILL_AI_ENABLED", "1")

    valid_output["findings"][0]["evidence_ids"] = [
        "F999"
    ]

    mock_response(monkeypatch, valid_output)

    with pytest.raises(ai.AIAnalysisError) as error:
        ai.generate_analysis(facts)

    assert error.value.status_code == 502


def test_invalid_priority_rejected(
    monkeypatch,
    facts,
    valid_output,
):

    monkeypatch.setenv("EXITDRILL_AI_ENABLED", "1")

    valid_output["recommendations"][0]["priority"] = (
        "extreme"
    )

    mock_response(monkeypatch, valid_output)

    with pytest.raises(ai.AIAnalysisError) as error:
        ai.generate_analysis(facts)

    assert error.value.status_code == 502


def test_duplicate_evidence_ids(
    monkeypatch,
    facts,
):

    monkeypatch.setenv("EXITDRILL_AI_ENABLED", "1")

    with pytest.raises(ai.AIAnalysisError) as error:
        ai.generate_analysis([facts[0], facts[0]])

    assert error.value.status_code == 422


def test_empty_facts_rejected(monkeypatch):

    monkeypatch.setenv("EXITDRILL_AI_ENABLED", "1")

    with pytest.raises(ai.AIAnalysisError) as error:
        ai.generate_analysis([])

    assert error.value.status_code == 422


def test_duplicate_references_rejected(
    monkeypatch,
    facts,
    valid_output,
):

    monkeypatch.setenv("EXITDRILL_AI_ENABLED", "1")

    valid_output["summary"]["evidence_ids"] = [
        "F1", "F1"
    ]

    mock_response(monkeypatch, valid_output)

    with pytest.raises(ai.AIAnalysisError) as error:
        ai.generate_analysis(facts)

    assert error.value.status_code == 502


def test_truncated_generation(
    monkeypatch,
    facts,
):

    monkeypatch.setenv("EXITDRILL_AI_ENABLED", "1")

    monkeypatch.setattr(
        ai,
        "_request_ollama",
        lambda payload: {
            "done": True,
            "done_reason": "length",
        },
    )

    with pytest.raises(ai.AIAnalysisError) as error:
        ai.generate_analysis(facts)

    assert error.value.status_code == 502


def test_local_ollama_request(
    monkeypatch,
    facts,
    valid_output,
):

    monkeypatch.setenv("EXITDRILL_AI_ENABLED", "1")

    original_client = httpx.Client

    def handler(request):

        assert str(request.url) == ai.OLLAMA_URL
        assert request.method == "POST"

        payload = json.loads(request.content)

        assert payload["model"] == "qwen3:8b"
        assert payload["stream"] is False
        assert payload["think"] is False
        assert isinstance(payload["format"], dict)

        return httpx.Response(
            200,
            json={
                "done": True,
                "done_reason": "stop",
                "message": {
                    "content": json.dumps(valid_output),
                },
            },
        )

    def client_factory(**kwargs):

        assert kwargs["trust_env"] is False
        assert kwargs["follow_redirects"] is False

        return original_client(
            transport=httpx.MockTransport(handler),
            **kwargs,
        )

    monkeypatch.setattr(
        ai.httpx,
        "Client",
        client_factory,
    )

    result = ai.generate_analysis(facts)

    assert isinstance(result, ai.AIAnalysis)


def test_unavailable_ollama(monkeypatch, facts):

    monkeypatch.setenv("EXITDRILL_AI_ENABLED", "1")

    original_client = httpx.Client

    def handler(request):
        raise httpx.ConnectError(
            "Connection unavailable",
            request=request,
        )

    def client_factory(**kwargs):

        return original_client(
            transport=httpx.MockTransport(handler),
            **kwargs,
        )

    monkeypatch.setattr(
        ai.httpx,
        "Client",
        client_factory,
    )

    with pytest.raises(ai.AIAnalysisError) as error:
        ai.generate_analysis(facts)

    assert error.value.status_code == 503