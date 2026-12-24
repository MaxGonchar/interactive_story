from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.domain import CharacterType, LLMUsageOperation, StoryType


# ---------------------------------------------------------------------------
# Story metadata  —  data/stories/<story_id>/story.yaml
# ---------------------------------------------------------------------------


class StoryYaml(BaseModel):
    title: str
    type: StoryType
    created_at: str


# ---------------------------------------------------------------------------
# Scene metadata  —  data/stories/<story_id>/scenes/<scene_id>/metadata.yaml
# ---------------------------------------------------------------------------


class SceneDescriptionYaml(BaseModel):
    general_scene_guide: str
    writing_style: str


class LLMDataYaml(BaseModel):
    model_id: str


class TokenUsageYaml(BaseModel):
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)
    total_tokens: int = Field(ge=0)


class LLMUsageYaml(BaseModel):
    id: UUID
    operation: LLMUsageOperation
    model_id: str
    provider_model_id: str
    provider_created: int = Field(ge=0)
    duration_ms: int = Field(ge=0)
    usage: TokenUsageYaml
    cost_usd: float | None = Field(default=None, ge=0)
    scene_id: int | None = Field(default=None, ge=1)
    message_id: int | None = Field(default=None, ge=1)
    step_id: int | None = Field(default=None, ge=1)
    character_id: str | None = None

    # TODO: refactor to decrease complexity
    @model_validator(mode="after")
    def validate_references(self) -> "LLMUsageYaml":
        if self.operation in {"scene_reply", "scene_summary", "character_action", "narration"}:
            if self.scene_id is None:
                raise ValueError("scene operations require scene_id")
            if self.step_id is not None:
                raise ValueError("scene operations cannot include step_id")
            if self.operation in {"character_action", "narration"}:
                if self.message_id is None:
                    raise ValueError(f"{self.operation} requires message_id")
                if self.operation == "character_action" and self.character_id is None:
                    raise ValueError("character_action requires character_id")
                if self.operation == "narration" and self.character_id is not None:
                    raise ValueError("narration cannot include character_id")
        elif self.operation == "character_memory_update":
            if self.scene_id is None:
                raise ValueError("character_memory_update requires scene_id")
            if self.character_id is None:
                raise ValueError("character_memory_update requires character_id")
            if self.message_id is not None or self.step_id is not None:
                raise ValueError(
                    "character_memory_update cannot include message_id or step_id"
                )
        elif self.operation == "choice_generation":
            if self.step_id is None:
                raise ValueError("choice_generation requires step_id")
            if self.scene_id is not None or self.message_id is not None:
                raise ValueError("choice_generation cannot include scene references")
        elif any(
            reference is not None
            for reference in (self.scene_id, self.message_id, self.step_id)
        ):
            raise ValueError("story_generation cannot include content references")

        if self.operation == "scene_summary" and self.message_id is not None:
            raise ValueError("scene_summary cannot include message_id")
        return self


class LLMUsageDocumentYaml(BaseModel):
    calls: list[LLMUsageYaml]


class SceneMetadataYaml(BaseModel):
    finished: bool = False
    character_ids: list[str]
    user_character_id: str | None
    scene_description: SceneDescriptionYaml
    scene_summary: list[str] | None = None
    context: list[str] | None = None


# ---------------------------------------------------------------------------
# Character card  —  data/stories/<story_id>/characters/<character_id>.yaml
# ---------------------------------------------------------------------------


class CharacterYaml(BaseModel):
    name: str
    type: CharacterType
    features: dict[str, str | list[str]] = {}
    memory: list[str] = []

    @model_validator(mode="after")
    def validate_world_description(self) -> "CharacterYaml":
        if self.type == "world":
            description = self.features.get("description")
            if not isinstance(description, str) or not description.strip():
                raise ValueError(
                    "World character cards require a non-blank features.description"
                )
        return self


# ---------------------------------------------------------------------------
# Scene messages  —  data/stories/<story_id>/scenes/<scene_id>/messages.yaml
# ---------------------------------------------------------------------------


class MessageYaml(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    llm_data: LLMDataYaml | None = None


class MessagesYaml(BaseModel):
    messages: list[MessageYaml]


class CharacterDrivenInputYaml(BaseModel):
    action: str | None
    author: str | None
    guidance: str | None = None
    internal: str | None = None
    speech: str | None = None
    tone: str | None = None
    character_action_format: Literal["structured"] | None = None

    @model_validator(mode="after")
    def validate_action(self) -> "CharacterDrivenInputYaml":
        if self.action is None and self.character_action_format != "structured":
            raise ValueError("action may be null only for structured character turns")
        if self.character_action_format == "structured" and not any(
            value is not None and value.strip()
            for value in (self.action, self.speech)
        ):
            raise ValueError("structured character turns require action or speech")
        return self


class CharacterDrivenLLMDataYaml(BaseModel):
    character_model_id: str | None
    narrator_model_id: str


class CharacterDrivenMessageYaml(BaseModel):
    id: int
    input: CharacterDrivenInputYaml | None = None
    narration: str
    llm_data: CharacterDrivenLLMDataYaml


class CharacterDrivenMessagesYaml(BaseModel):
    messages: list[CharacterDrivenMessageYaml]


# ---------------------------------------------------------------------------
# Model registry — data/models.yaml
# ---------------------------------------------------------------------------


class ModelYaml(BaseModel):
    name: str = Field(min_length=1)
    provider_model_id: str = Field(alias="providerModelID", min_length=1)
    default: bool = False

    model_config = ConfigDict(populate_by_name=True)


class ModelRegistryYaml(BaseModel):
    models: dict[str, ModelYaml]


# ---------------------------------------------------------------------------
# Choice-driven story  —  data/stories/<story_id>/story.yaml (choice_driven)
# ---------------------------------------------------------------------------


class ChoiceDrivenStoryYaml(BaseModel):
    title: str
    type: Literal["choice_driven"]
    created_at: str
    user_character_id: str
    character_ids: list[str]
    writing_style: str
    plot_directions: list[str]


# ---------------------------------------------------------------------------
# Choice-driven history  —  data/stories/<story_id>/history.yaml
# ---------------------------------------------------------------------------


class ChoiceYaml(BaseModel):
    action: str
    consequence: str


class StepYaml(BaseModel):
    id: int
    incoming_choice: ChoiceYaml | None
    text: str
    choices: list[ChoiceYaml]


class HistoryYaml(BaseModel):
    steps: list[StepYaml]
