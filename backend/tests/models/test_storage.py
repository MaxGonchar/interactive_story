from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from app.models.storage import (
    CharacterYaml,
    CharacterDrivenInputYaml,
    CharacterDrivenLLMDataYaml,
    CharacterDrivenMessageYaml,
    CharacterDrivenMessagesYaml,
    ChoiceDrivenStoryYaml,
    ChoiceYaml,
    HistoryYaml,
    LLMUsageDocumentYaml,
    LLMUsageYaml,
    MessageYaml,
    MessagesYaml,
    SceneDescriptionYaml,
    SceneMetadataYaml,
    StepYaml,
    StoryYaml,
)

STORY_ID = "8fa93a9e-8dad-4fcb-b9cf-8e39f1707ec8"
FIXTURE_ROOT = Path(__file__).parents[3] / "data-test" / "stories"


# ---------------------------------------------------------------------------
# StoryYaml / SceneRefYaml
# ---------------------------------------------------------------------------


def test_story_yaml_parses_fixture():
    with open(f"{FIXTURE_ROOT}/{STORY_ID}/story.yaml") as f:
        data = yaml.safe_load(f)
    story = StoryYaml(**data)
    assert story.title == "Mila and Bun"
    assert story.type == "scene"
    assert story.created_at == "2024-06-01T12:00:00Z"


def test_story_yaml_accepts_character_driven_type():
    story = StoryYaml(
        title="The Black Harbor",
        type="character_driven",
        created_at="2026-10-05T12:00:00Z",
    )

    assert story.type == "character_driven"


def test_story_yaml_missing_title_raises():
    with pytest.raises(ValidationError):
        StoryYaml()


# ---------------------------------------------------------------------------
# SceneMetadataYaml / SceneDescriptionYaml
# ---------------------------------------------------------------------------


def test_scene_metadata_parses_fixture():
    with open(f"{FIXTURE_ROOT}/{STORY_ID}/scenes/1/meta.yaml") as f:
        data = yaml.safe_load(f)
    meta = SceneMetadataYaml(**data)
    assert meta.user_character_id == "max"
    assert isinstance(meta.scene_description, SceneDescriptionYaml)


def test_scene_metadata_scene_summary_is_optional_none():
    meta = SceneMetadataYaml(
        finished=False,
        character_ids=["mila"],
        user_character_id="max",
        scene_description=SceneDescriptionYaml(
            general_scene_guide="Guide.",
            writing_style="Style.",
        ),
    )
    assert meta.scene_summary is None


def test_scene_metadata_yaml_accepts_null_user_character_id():
    meta = SceneMetadataYaml(
        finished=False,
        character_ids=["mila"],
        user_character_id=None,
        scene_description=SceneDescriptionYaml(
            general_scene_guide="Guide.",
            writing_style="Style.",
        ),
    )

    assert meta.user_character_id is None


def test_scene_metadata_yaml_context_defaults_none():
    meta = SceneMetadataYaml(
        finished=False,
        character_ids=["mila"],
        user_character_id="max",
        scene_description=SceneDescriptionYaml(
            general_scene_guide="Guide.",
            writing_style="Style.",
        ),
    )
    assert meta.context is None


def test_scene_metadata_yaml_accepts_context_list():
    meta = SceneMetadataYaml(
        finished=False,
        character_ids=["mila"],
        user_character_id="max",
        scene_description=SceneDescriptionYaml(
            general_scene_guide="Guide.",
            writing_style="Style.",
        ),
        context=["Context line one.", "Context line two."],
    )
    assert meta.context == ["Context line one.", "Context line two."]


def test_scene_metadata_accepts_scene_summary_list():
    meta = SceneMetadataYaml(
        finished=True,
        character_ids=["mila"],
        user_character_id="max",
        scene_description=SceneDescriptionYaml(
            general_scene_guide="G.",
            writing_style="S.",
        ),
        scene_summary=["A brief summary of the scene."],
    )
    assert meta.scene_summary == ["A brief summary of the scene."]


def test_scene_metadata_missing_character_ids_raises():
    with pytest.raises(ValidationError):
        SceneMetadataYaml(
            finished=False,
            user_character_id="max",
            scene_description=SceneDescriptionYaml(
                general_scene_guide="G.", writing_style="S."
            ),
        )


def test_scene_metadata_missing_user_character_id_raises():
    with pytest.raises(ValidationError):
        SceneMetadataYaml(
            finished=False,
            character_ids=["mila"],
            scene_description=SceneDescriptionYaml(
                general_scene_guide="G.", writing_style="S."
            ),
        )


# ---------------------------------------------------------------------------
# CharacterYaml
# ---------------------------------------------------------------------------


def test_character_yaml_parses_fixture():
    with open(f"{FIXTURE_ROOT}/{STORY_ID}/characters/mila.yaml") as f:
        data = yaml.safe_load(f)
    char = CharacterYaml(**data)
    assert char.name == "Mila"


def test_character_yaml_defaults():
    char = CharacterYaml(name="Bun", type="character")
    assert char.features == {}
    assert char.memory == []
    assert char.type == "character"


def test_character_yaml_with_features_and_memory():
    char = CharacterYaml(
        name="Bun",
        type="character",
        features={"appearance": "Fluffy.", "traits": ["Curious", "Playful"]},
        memory=["Learned to use a toilet."],
    )
    assert char.features["appearance"] == "Fluffy."
    assert char.features["traits"] == ["Curious", "Playful"]
    assert char.memory == ["Learned to use a toilet."]


def test_character_yaml_missing_name_raises():
    with pytest.raises(ValidationError):
        CharacterYaml(type="character")


@pytest.mark.parametrize("data", [{"name": "Bun"}, {"name": "Bun", "type": "npc"}])
def test_character_yaml_requires_valid_type(data):
    with pytest.raises(ValidationError):
        CharacterYaml.model_validate(data)


def test_world_character_yaml_requires_non_blank_description():
    with pytest.raises(ValidationError, match="non-blank features.description"):
        CharacterYaml(name="World", type="world", features={"description": "  "})


def test_world_character_yaml_accepts_description_and_other_features():
    char = CharacterYaml(
        name="World",
        type="world",
        features={
            "description": "An ancient, living realm.",
            "history": "The northern kingdoms are at war.",
        },
    )

    assert char.features == {
        "description": "An ancient, living realm.",
        "history": "The northern kingdoms are at war.",
    }


# ---------------------------------------------------------------------------
# MessagesYaml / MessageYaml
# ---------------------------------------------------------------------------


def test_messages_yaml_parses_fixture():
    with open(f"{FIXTURE_ROOT}/{STORY_ID}/scenes/1/messages.yaml") as f:
        data = yaml.safe_load(f)
    msgs = MessagesYaml(**data)
    assert len(msgs.messages) >= 1
    assert isinstance(msgs.messages[0], MessageYaml)


def test_message_yaml_valid_roles():
    user_msg = MessageYaml(id=1, role="user", content="Hello.")
    asst_msg = MessageYaml(id=2, role="assistant", content="Hi.")
    assert user_msg.role == "user"
    assert asst_msg.role == "assistant"


def test_message_yaml_invalid_role_raises():
    with pytest.raises(ValidationError):
        MessageYaml(id=3, role="narrator", content="Narration.")


def test_messages_yaml_missing_messages_raises():
    with pytest.raises(ValidationError):
        MessagesYaml()


# ---------------------------------------------------------------------------
# Character-driven messages
# ---------------------------------------------------------------------------


def test_character_driven_messages_yaml_parses_opening_and_turn_items():
    messages = CharacterDrivenMessagesYaml(
        messages=[
            {
                "id": 1,
                "narration": "A bell rings through the fog.",
                "llm_data": {
                    "character_model_id": "character-model",
                    "narrator_model_id": "narrator-model",
                },
            },
            {
                "id": 2,
                "input": {
                    "action": "I look for the nearest light source.",
                    "author": None,
                },
                "narration": "A lantern swings near a wooden post.",
                "llm_data": {
                    "character_model_id": None,
                    "narrator_model_id": "narrator-model",
                },
            },
        ]
    )

    assert messages.messages[0].input is None
    assert messages.messages[0].llm_data.character_model_id == "character-model"
    assert messages.messages[1].input == CharacterDrivenInputYaml(
        action="I look for the nearest light source.", author=None
    )
    assert messages.messages[1].llm_data == CharacterDrivenLLMDataYaml(
        character_model_id=None, narrator_model_id="narrator-model"
    )


def test_character_driven_input_yaml_parses_structured_character_fields():
    input_data = CharacterDrivenInputYaml(
        action="Raises a lantern.",
        author="navigator",
        internal="The path is clear.",
        speech="Stay close.",
        tone="Wary",
    )

    assert input_data.model_dump() == {
        "action": "Raises a lantern.",
        "author": "navigator",
        "guidance": None,
        "internal": "The path is clear.",
        "speech": "Stay close.",
        "tone": "Wary",
        "character_action_format": None,
    }


def test_character_driven_input_yaml_accepts_null_action_with_structured_marker():
    input_data = CharacterDrivenInputYaml(
        action=None,
        author="navigator",
        speech="Stay close.",
        character_action_format="structured",
    )

    assert input_data.action is None
    assert input_data.speech == "Stay close."


def test_character_driven_input_yaml_rejects_null_action_without_marker():
    with pytest.raises(ValidationError):
        CharacterDrivenInputYaml(action=None, author="navigator", speech="Stay close.")


def test_character_driven_input_yaml_rejects_empty_marked_turn():
    with pytest.raises(ValidationError):
        CharacterDrivenInputYaml(
            action=None,
            author="navigator",
            speech=" ",
            character_action_format="structured",
        )


def test_character_driven_message_requires_llm_data():
    with pytest.raises(ValidationError):
        CharacterDrivenMessageYaml(
            id=1,
            narration="A bell rings through the fog.",
        )


@pytest.mark.parametrize(
    "llm_data",
    [
        {"character_model_id": None},
        {"character_model_id": None, "narrator_model_id": None},
    ],
)
def test_character_driven_llm_data_requires_narrator_model_id(llm_data):
    with pytest.raises(ValidationError):
        CharacterDrivenLLMDataYaml(**llm_data)


@pytest.mark.parametrize("author", ["navigator", None])
def test_character_driven_input_accepts_string_or_null_author(author):
    input_data = CharacterDrivenInputYaml(action="Take the lead.", author=author)

    assert input_data.author == author


# ---------------------------------------------------------------------------
# LLM usage
# ---------------------------------------------------------------------------


def test_llm_usage_yaml_round_trips_nullable_cost():
    usage = LLMUsageYaml(
        id="f58ec747-7004-4d2c-b749-67b8f0c2e845",
        operation="scene_reply",
        model_id="default",
        provider_model_id="provider-model",
        provider_created=1739928524,
        duration_ms=1243,
        scene_id=2,
        usage={"prompt_tokens": 612, "completion_tokens": 146, "total_tokens": 758},
        cost_usd=None,
    )
    document = LLMUsageDocumentYaml(calls=[usage])

    assert document.model_dump(mode="json") == {
        "calls": [
            {
                "id": "f58ec747-7004-4d2c-b749-67b8f0c2e845",
                "operation": "scene_reply",
                "model_id": "default",
                "provider_model_id": "provider-model",
                "provider_created": 1739928524,
                "duration_ms": 1243,
                "usage": {
                    "prompt_tokens": 612,
                    "completion_tokens": 146,
                    "total_tokens": 758,
                },
                "cost_usd": None,
                "scene_id": 2,
                "message_id": None,
                "step_id": None,
                "character_id": None,
            }
        ]
    }


def test_llm_usage_document_requires_calls():
    with pytest.raises(ValidationError):
        LLMUsageDocumentYaml()


@pytest.mark.parametrize(
    ("operation", "references"),
    [
        ("character_action", {"scene_id": 1, "message_id": 2, "character_id": "navigator"}),
        ("narration", {"scene_id": 1, "message_id": 2}),
        ("character_memory_update", {"scene_id": 1, "character_id": "navigator"}),
    ],
)
def test_llm_usage_yaml_accepts_character_driven_references(operation, references):
    usage = LLMUsageYaml(
        id="f58ec747-7004-4d2c-b749-67b8f0c2e850",
        operation=operation,
        model_id="default",
        provider_model_id="provider-model",
        provider_created=1739928524,
        duration_ms=1243,
        usage={"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
        **references,
    )

    assert usage.operation == operation


@pytest.mark.parametrize(
    ("operation", "references"),
    [
        ("character_action", {"scene_id": 1, "message_id": 2}),
        ("character_action", {"message_id": 2, "character_id": "navigator"}),
        ("character_action", {"scene_id": 1, "character_id": "navigator"}),
        (
            "character_action",
            {"scene_id": 1, "message_id": 2, "step_id": 3, "character_id": "navigator"},
        ),
        ("narration", {"message_id": 2}),
        ("narration", {"scene_id": 1}),
        ("narration", {"scene_id": 1, "message_id": 2, "step_id": 3}),
        (
            "narration",
            {"scene_id": 1, "message_id": 2, "character_id": "navigator"},
        ),
        ("character_memory_update", {"character_id": "navigator"}),
        ("character_memory_update", {"scene_id": 1}),
        (
            "character_memory_update",
            {"scene_id": 1, "character_id": "navigator", "message_id": 2},
        ),
        (
            "character_memory_update",
            {"scene_id": 1, "character_id": "navigator", "step_id": 3},
        ),
    ],
)
def test_llm_usage_yaml_rejects_invalid_character_driven_references(
    operation, references
):
    with pytest.raises(ValidationError):
        LLMUsageYaml(
            id="f58ec747-7004-4d2c-b749-67b8f0c2e851",
            operation=operation,
            model_id="default",
            provider_model_id="provider-model",
            provider_created=1739928524,
            duration_ms=1243,
            usage={"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
            **references,
        )


# ---------------------------------------------------------------------------
# ChoiceDrivenStoryYaml
# ---------------------------------------------------------------------------


def test_choice_driven_story_yaml_fields():
    story = ChoiceDrivenStoryYaml(
        title="Fog City",
        type="choice_driven",
        created_at="2024-06-01T12:00:00Z",
        user_character_id="john",
        character_ids=["john"],
        writing_style="Dark and suspenseful",
        plot_directions=["Romance", "Betrayal"],
    )
    assert story.created_at == "2024-06-01T12:00:00Z"
    assert story.type == "choice_driven"
    assert story.plot_directions == ["Romance", "Betrayal"]


def test_choice_driven_story_yaml_missing_writing_style_raises():
    with pytest.raises(ValidationError):
        ChoiceDrivenStoryYaml(
            title="Fog City",
            type="choice_driven",
            created_at="2024-06-01T12:00:00Z",
            user_character_id="john",
            character_ids=[],
            plot_directions=[],
        )


def test_choice_driven_story_yaml_missing_user_character_id_raises():
    with pytest.raises(ValidationError):
        ChoiceDrivenStoryYaml(
            title="Fog City",
            type="choice_driven",
            created_at="2024-06-01T12:00:00Z",
            character_ids=["john"],
            writing_style="Dark and suspenseful",
            plot_directions=["Romance"],
        )


# ---------------------------------------------------------------------------
# ChoiceYaml
# ---------------------------------------------------------------------------


def test_choice_yaml_fields():
    c = ChoiceYaml(action="Enter fog", consequence="A figure appears")
    assert c.action == "Enter fog"
    assert c.consequence == "A figure appears"


def test_choice_yaml_missing_field_raises():
    with pytest.raises(ValidationError):
        ChoiceYaml(action="only action")


# ---------------------------------------------------------------------------
# StepYaml
# ---------------------------------------------------------------------------


def test_step_yaml_first_step_no_incoming_choice():
    step = StepYaml(
        id=1,
        incoming_choice=None,
        text="The harbor fog rolled in.",
        choices=[ChoiceYaml(action="Enter", consequence="Mystery")],
    )
    assert step.incoming_choice is None
    assert len(step.choices) == 1


def test_step_yaml_with_incoming_choice():
    step = StepYaml(
        id=2,
        incoming_choice=ChoiceYaml(action="Run", consequence="Escape"),
        text="You flee.",
        choices=[],
    )
    assert step.incoming_choice.action == "Run"
    assert step.choices == []


def test_step_yaml_missing_text_raises():
    with pytest.raises(ValidationError):
        StepYaml(id=1, incoming_choice=None, choices=[])


# ---------------------------------------------------------------------------
# HistoryYaml
# ---------------------------------------------------------------------------


def test_history_yaml_empty_steps():
    h = HistoryYaml(steps=[])
    assert h.steps == []


def test_history_yaml_with_steps():
    h = HistoryYaml(
        steps=[
            StepYaml(id=1, incoming_choice=None, text="Intro.", choices=[]),
            StepYaml(
                id=2,
                incoming_choice=ChoiceYaml(action="Go", consequence="Arrive"),
                text="You arrive.",
                choices=[],
            ),
        ]
    )
    assert len(h.steps) == 2
    assert h.steps[0].id == 1


def test_history_yaml_missing_steps_raises():
    with pytest.raises(ValidationError):
        HistoryYaml()
