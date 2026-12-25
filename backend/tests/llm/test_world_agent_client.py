from __future__ import annotations

import types
from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.language_models.chat_models import BaseChatModel

from app.exceptions import LLMError
from app.llm.world_agent_client import WorldAgentClient, WorldTurnOutput


def _client(content):
    captured = []

    async def invoke(messages):
        captured.append(messages)
        return types.SimpleNamespace(
            content=content,
            response_metadata={
                "provider_model_id": "provider-model",
                "provider_created": 1,
                "duration_ms": 10,
            },
            usage_metadata={"input_tokens": 1, "output_tokens": 2, "total_tokens": 3},
        )

    model = MagicMock(spec=BaseChatModel)
    model.ainvoke = AsyncMock(side_effect=invoke)
    return WorldAgentClient(model), captured


@pytest.mark.asyncio
@pytest.mark.parametrize("guidance", [None, "", "GUIDANCE_SENTINEL"])
async def test_world_prompt_contains_only_explicit_context(guidance):
    client, captured = _client('{"action":"A bell rings."}')

    completion = await client.invoke(
        world_description="DESCRIPTION_SENTINEL",
        world_history=["EVENT_SENTINEL"],
        scene_narrations=["FIRST_NARRATION", "SECOND_NARRATION"],
        player_guidance=guidance,
    )

    system, user = captured[0]
    assert "DESCRIPTION_SENTINEL" in system.content
    assert "EVENT_SENTINEL" in system.content
    assert "FIRST_NARRATION\n\nSECOND_NARRATION" in user.content
    assert ("GUIDANCE_SENTINEL" in user.content) == bool(guidance)
    assert completion.result == WorldTurnOutput(action="A bell rings.")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "content",
    [
        "",
        " ",
        '{"action":"incomplete"',
        "```json\n{\"action\":\"bell\"}\n```",
        "{}",
        '{"action":""}',
        '{"action":"   "}',
        '{"action":null}',
        '{"action":42}',
        '{"action":"bell","internal":"private"}',
        '{"action":"bell","speech":"hello"}',
        '{"action":"one","action":"two"}',
        '["bell"]',
    ],
)
async def test_world_output_rejects_malformed_or_unexpected_fields(content):
    client, _ = _client(content)

    with pytest.raises(LLMError):
        await client.invoke("World", [], ["Opening"])
