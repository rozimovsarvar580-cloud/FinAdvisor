import json

import pytest

from finadvisor_api import ai_client
from finadvisor_api.ai_client import AIClientError, get_ai_provider_config


@pytest.fixture(autouse=True)
def clear_ai_config_cache():
    get_ai_provider_config.cache_clear()
    yield
    get_ai_provider_config.cache_clear()


def test_file_configuration_takes_precedence_and_is_cached(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "test-ai-config.json"
    config_path.write_text(
        json.dumps(
            {"provider": "openai", "api_key": "file-test-key", "model": "file-model"}
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(ai_client, "AI_CONFIG_PATH", config_path)
    monkeypatch.setenv("OPENAI_API_KEY", "environment-test-key")
    monkeypatch.setenv("OPENAI_MODEL", "environment-model")

    loaded = get_ai_provider_config()
    config_path.write_text(
        json.dumps(
            {"provider": "openai", "api_key": "changed-test-key", "model": "changed"}
        ),
        encoding="utf-8",
    )

    assert loaded.provider == "openai"
    assert loaded.api_key == "file-test-key"
    assert loaded.model == "file-model"
    assert get_ai_provider_config() is loaded
    assert "file-test-key" not in repr(loaded)


<<<<<<< HEAD
=======
def test_gemini_file_configuration_is_supported(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "test-gemini-config.json"
    config_path.write_text(
        json.dumps(
            {
                "provider": "gemini",
                "api_key": "gemini-file-test-key",
                "model": "gemini-3.5-flash-lite",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(ai_client, "AI_CONFIG_PATH", config_path)

    loaded = get_ai_provider_config()

    assert loaded.provider == "gemini"
    assert loaded.api_key == "gemini-file-test-key"
    assert loaded.model == "gemini-3.5-flash-lite"
    assert "gemini-file-test-key" not in repr(loaded)


>>>>>>> loop/work
def test_environment_key_is_used_when_config_file_is_missing(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ai_client, "AI_CONFIG_PATH", tmp_path / "missing-config.json")
<<<<<<< HEAD
=======
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
>>>>>>> loop/work
    monkeypatch.setenv("OPENAI_API_KEY", "environment-test-key")
    monkeypatch.setenv("OPENAI_MODEL", "environment-model")

    loaded = get_ai_provider_config()

    assert loaded.provider == "openai"
    assert loaded.api_key == "environment-test-key"
    assert loaded.model == "environment-model"


<<<<<<< HEAD
=======
def test_gemini_environment_key_is_used_before_legacy_openai(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ai_client, "AI_CONFIG_PATH", tmp_path / "missing-config.json")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-environment-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-model")
    monkeypatch.setenv("OPENAI_API_KEY", "legacy-openai-test-key")

    loaded = get_ai_provider_config()

    assert loaded.provider == "gemini"
    assert loaded.api_key == "gemini-environment-test-key"
    assert loaded.model == "gemini-test-model"


>>>>>>> loop/work
def test_missing_configuration_raises_explicit_error_without_key_material(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ai_client, "AI_CONFIG_PATH", tmp_path / "missing-config.json")
<<<<<<< HEAD
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with pytest.raises(AIClientError, match="ai.config.json or OPENAI_API_KEY") as error:
=======
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with pytest.raises(AIClientError, match="ai.config.json, GEMINI_API_KEY, or OPENAI_API_KEY") as error:
>>>>>>> loop/work
        get_ai_provider_config()

    assert "test-key" not in str(error.value)


@pytest.mark.parametrize(
    ("contents", "message"),
    [
        ("", "not valid JSON"),
        ('{"provider":"unknown","api_key":"private-test-key","model":"m"}', "not supported"),
        ('{"provider":"openai","api_key":"","model":"m"}', "API key"),
        ('{"provider":"openai","api_key":"private-test-key","model":""}', "model"),
        ("[]", "must contain an object"),
    ],
)
def test_invalid_file_configuration_fails_explicitly_without_leaking_key(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
    contents: str,
    message: str,
) -> None:
    config_path = tmp_path / "test-ai-config.json"
    config_path.write_text(contents, encoding="utf-8")
    monkeypatch.setattr(ai_client, "AI_CONFIG_PATH", config_path)

    with pytest.raises(AIClientError, match=message) as error:
        get_ai_provider_config()

    assert "private-test-key" not in str(error.value)
