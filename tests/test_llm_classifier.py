
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.schemas.triage_output import Priority, Authenticity
from app.services.triage.llm_classifier import (
    classify_notice,
    GeminiClassification,
)


def valid_classification():
    return GeminiClassification(
        priority=Priority.P1,
        confidence=0.95,
        authenticity=Authenticity.LIKELY_AUTHENTIC,
        reasons=["Legal notice detected"],
    )


@patch("app.services.triage.llm_classifier.settings")
def test_missing_api_key_raises_error(mock_settings):
    mock_settings.gemini_api_key = None

    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        classify_notice("Notice", "Legal notice content")


@patch("app.services.triage.llm_classifier.genai.Client")
@patch("app.services.triage.llm_classifier.settings")
def test_valid_response_returns_triage_output(mock_settings, mock_client):
    mock_settings.gemini_api_key.get_secret_value.return_value = "test-key"
    mock_settings.gemini_model = "test-model"

    mock_response = MagicMock()
    mock_response.parsed = valid_classification()

    mock_client.return_value.models.generate_content.return_value = mock_response

    result = classify_notice("Notice", "Legal notice content")

    assert result.priority == Priority.P1
    assert result.confidence == 0.95
    assert result.authenticity == Authenticity.LIKELY_AUTHENTIC
    assert result.reasons == ["Legal notice detected"]


@patch("app.services.triage.llm_classifier.genai.Client")
@patch("app.services.triage.llm_classifier.settings")
def test_empty_response_raises_error(mock_settings, mock_client):
    mock_settings.gemini_api_key.get_secret_value.return_value = "test-key"
    mock_settings.gemini_model = "test-model"

    mock_response = MagicMock()
    mock_response.parsed = None

    mock_client.return_value.models.generate_content.return_value = mock_response

    with pytest.raises(ValueError, match="no valid structured"):
        classify_notice("Notice", "Legal notice content")


@patch("app.services.triage.llm_classifier.genai.Client")
@patch("app.services.triage.llm_classifier.settings")
def test_api_failure_raises_runtime_error(mock_settings, mock_client):
    mock_settings.gemini_api_key.get_secret_value.return_value = "test-key"
    mock_settings.gemini_model = "test-model"

    mock_client.return_value.models.generate_content.side_effect = (
        ConnectionError("Network unavailable")
    )

    with pytest.raises(RuntimeError, match="classification request failed"):
        classify_notice("Notice", "Legal notice content")
