from __future__ import annotations

from wechat_relationship_ai.infrastructure.llm_client import OpenAICompatibleClient


def test_redacted_for_log_omits_image_data_urls(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    client = OpenAICompatibleClient(raw_output_dir=None)
    data_url = "data:image/png;base64,aW1hZ2U="

    redacted = client._redacted_for_log(  # noqa: SLF001 - this guards raw debug logging.
        [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "看图"},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            }
        ]
    )

    assert data_url not in repr(redacted)
    assert redacted[0]["content"][1]["image_url"]["url"] == "[image data_url omitted]"
