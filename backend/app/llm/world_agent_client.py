from __future__ import annotations

import json

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, ConfigDict, field_validator

from app.exceptions import LLMError
from app.llm.logging_config import (
    configure_llm_logger,
    log_prompt_messages,
    log_response_content,
)
from app.llm.models import LLMCompletion, parse_llm_completion
from app.llm.prompt_builder import CharacterDrivenPromptBuilder, build_world_agent_context


class WorldTurnOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    action: str

    @field_validator("action")
    @classmethod
    def require_nonblank_action(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("World action must not be blank")
        return value


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate output field")
        result[key] = value
    return result


class WorldAgentClient:
    def __init__(self, model: BaseChatModel) -> None:
        self._model = model
        self._parser = PydanticOutputParser(pydantic_object=WorldTurnOutput)
        self._prompt_builder = CharacterDrivenPromptBuilder()
        self._logger = configure_llm_logger("app.llm.world_agent")

    async def invoke(
        self,
        world_description: str,
        world_history: list[str],
        scene_narrations: list[str],
        player_guidance: str | None = None,
    ) -> LLMCompletion:
        context = build_world_agent_context(
            world_description, world_history, scene_narrations, player_guidance
        )
        variables = context.model_dump()
        variables["format_instructions"] = self._parser.get_format_instructions()
        messages = [
            SystemMessage(self._prompt_builder.render("world_agent_system.j2", **variables)),
            HumanMessage(self._prompt_builder.render("world_agent_user.j2", **variables)),
        ]
        log_prompt_messages(self._logger, messages)

        response = await self._model.ainvoke(messages)
        if not isinstance(response.content, str) or not response.content.strip():
            raise LLMError("World agent returned an empty response.")
        log_response_content(self._logger, response.content)
        try:
            data = json.loads(response.content, object_pairs_hook=_unique_object)
            result = WorldTurnOutput.model_validate(data)
        except ValueError as exc:
            raise LLMError("World agent returned invalid structured output.") from exc
        return parse_llm_completion(response).model_copy(update={"result": result})
