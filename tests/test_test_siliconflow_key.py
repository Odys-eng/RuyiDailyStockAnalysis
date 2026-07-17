from pathlib import Path

import pytest

from scripts.test_siliconflow_key import (
    EXIT_ACCOUNT_OR_MODEL,
    EXIT_AUTH,
    EXIT_NETWORK,
    CheckFailure,
    exit_code_for_http,
    extract_model_ids,
    read_key,
    redact_secrets,
    select_model,
)


def test_read_key_accepts_one_valid_line(tmp_path: Path) -> None:
    key_file = tmp_path / "key.txt"
    key_file.write_text("sk-example_123456789\n", encoding="utf-8")

    assert read_key(key_file) == "sk-example_123456789"


@pytest.mark.parametrize(
    "content",
    [
        "",
        "first\nsecond\n",
        "not-a-key\n",
        "sk-has whitespace\n",
    ],
)
def test_read_key_rejects_invalid_content(tmp_path: Path, content: str) -> None:
    key_file = tmp_path / "key.txt"
    key_file.write_text(content, encoding="utf-8")

    with pytest.raises(CheckFailure) as exc_info:
        read_key(key_file)

    assert exc_info.value.stage == "input"


def test_redact_secrets_removes_explicit_and_embedded_keys() -> None:
    key = "sk-secret_123456789"
    value = f"Authorization: Bearer {key}; duplicated={key}"

    redacted = redact_secrets(value, key)

    assert key not in redacted
    assert "Bearer ***" in redacted


def test_extract_model_ids_deduplicates_and_ignores_invalid_items() -> None:
    payload = {
        "data": [
            {"id": "Qwen/Qwen3-8B"},
            {"id": "Qwen/Qwen3-8B"},
            {"id": "deepseek-ai/DeepSeek-V3.2"},
            {},
            "invalid",
        ]
    }

    assert extract_model_ids(payload) == [
        "Qwen/Qwen3-8B",
        "deepseek-ai/DeepSeek-V3.2",
    ]


def test_select_model_prefers_known_low_cost_chat_model() -> None:
    model_ids = [
        "deepseek-ai/DeepSeek-V3.2",
        "Qwen/Qwen3-14B",
        "Qwen/Qwen3-8B",
    ]

    assert select_model(model_ids) == "Qwen/Qwen3-8B"


def test_select_model_honors_explicit_available_model() -> None:
    model_ids = ["model-a", "model-b"]

    assert select_model(model_ids, "model-b") == "model-b"


def test_select_model_rejects_unavailable_explicit_model() -> None:
    with pytest.raises(CheckFailure) as exc_info:
        select_model(["model-a"], "model-b")

    assert exc_info.value.exit_code == EXIT_ACCOUNT_OR_MODEL


def test_http_status_exit_codes_are_stable() -> None:
    assert exit_code_for_http(401) == EXIT_AUTH
    assert exit_code_for_http(403) == EXIT_ACCOUNT_OR_MODEL
    assert exit_code_for_http(429) == EXIT_ACCOUNT_OR_MODEL
    assert exit_code_for_http(503) == EXIT_NETWORK
