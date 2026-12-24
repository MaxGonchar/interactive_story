from __future__ import annotations

import pytest
from pydantic import ValidationError
from uuid import UUID

from app.models.domain import (
    CharacterCard,
    CharacterDrivenInput,
    CharacterDrivenLLMData,
    CharacterDrivenMessage,
    CharacterTurnOutput,
    Choice,
    ChoiceDrivenStoryMeta,
    get_character_driven_turn_type,
    LLMUsage,
    Message,
    SceneDescription,
    SceneMetadata,
    SceneRef,
    Step,
    StoryIndexItem,
    StoryMeta,
    TokenUsage,
)
from app.models.storage import (
    CharacterDrivenInputYaml,
    CharacterDrivenLLMDataYaml,
    CharacterDrivenMessageYaml,
)


def test_story_index_item():
    item = StoryIndexItem(
        id="8fa93a9e-8dad-4fcb-b9cf-8e39f1707ec8",
        title="Mila and Bun",
        created_at="2024-06-01T12:00:00Z",
        type="scene",
    )
    assert item.id == "8fa93a9e-8dad-4fcb-b9cf-8e39f1707ec8"
    assert item.title == "Mila and Bun"
    assert item.type == "scene"


def test_story_index_item_type_choice_driven():
    item = StoryIndexItem(
        id="abc",
        title="Test",
        created_at="2024-06-01T12:00:00Z",
        type="choice_driven",
    )
    assert item.type == "choice_driven"


def test_character_driven_story_type_is_supported_for_list_and_detail():
    item = StoryIndexItem(
        id="abc",
        title="Test",
        created_at="2024-06-01T12:00:00Z",
        type="character_driven",
    )
    story = StoryMeta(
        id="abc",
        title="Test",
        scenes=[],
        active_scene_id=None,
        type="character_driven",
    )

    assert item.type == story.type == "character_driven"


def test_scene_ref_defaults():
    ref = SceneRef(id=2, finished=False)
    assert ref.id == 2
    assert ref.finished is False


def test_story_meta():
    meta = StoryMeta(
        id="8fa93a9e-8dad-4fcb-b9cf-8e39f1707ec8",
        title="Mila and Bun",
        scenes=[SceneRef(id=1, finished=True), SceneRef(id=2, finished=False)],
        active_scene_id=2,
    )
    assert meta.active_scene_id == 2
    assert len(meta.scenes) == 2


def test_story_meta_active_scene_id_none():
    meta = StoryMeta(
        id="abc",
        title="Test",
        scenes=[],
        active_scene_id=None,
    )
    assert meta.active_scene_id is None


def test_character_card_defaults():
    card = CharacterCard(id="bun", name="Bun", type="character")
    assert card.features == {}
    assert card.memory == []
    assert card.type == "character"


def test_character_card_with_features_and_memory():
    card = CharacterCard(
        id="mila",
        name="Mila",
        type="character",
        features={
            "appearance": "Tall and wiry.",
            "traits": ["Cynical", "Resourceful"],
        },
        memory=["Day one. Reflection: Felt overwhelmed."],
    )
    assert card.features["traits"] == ["Cynical", "Resourceful"]
    assert card.memory == ["Day one. Reflection: Felt overwhelmed."]


def test_character_card_requires_type():
    with pytest.raises(ValidationError):
        CharacterCard(id="bun", name="Bun")


def test_world_character_card_requires_non_blank_description():
    with pytest.raises(ValidationError, match="non-blank features.description"):
        CharacterCard(
            id="world",
            name="World",
            type="world",
            features={"description": " "},
        )


# ---------------------------------------------------------------------------
# CharacterCard.to_prompt_text()
# ---------------------------------------------------------------------------


def test_to_prompt_text_string_feature_renders_as_plain_text():
    card = CharacterCard(
        id="c", name="Ghost", type="character",
        features={"appearance": "Tall and pale."},
    )
    result = card.to_prompt_text()
    assert "### Appearance" in result
    assert "Tall and pale." in result


def test_to_prompt_text_list_feature_renders_as_bullet_points():
    card = CharacterCard(
        id="c", name="Ghost", type="character",
        features={"traits": ["Brave", "Curious"]},
    )
    result = card.to_prompt_text()
    assert "### Traits" in result
    assert "- Brave" in result
    assert "- Curious" in result


def test_to_prompt_text_feature_key_is_title_cased():
    card = CharacterCard(
        id="c", name="Ghost", type="character",
        features={"speech_patterns": ["Short sentences."]},
    )
    result = card.to_prompt_text()
    assert "### Speech Patterns" in result


def test_to_prompt_text_memory_section_present_when_non_empty():
    card = CharacterCard(
        id="c", name="Ghost", type="character",
        memory=["Encountered a stranger."],
    )
    result = card.to_prompt_text()
    assert "### Memory" in result
    assert "- Encountered a stranger." in result


def test_to_prompt_text_memory_section_omitted_when_empty():
    card = CharacterCard(id="c", name="Ghost", type="character", memory=[])
    result = card.to_prompt_text()
    assert "### Memory" not in result


def test_to_prompt_text_empty_features_produces_only_name_header():
    card = CharacterCard(id="c", name="Ghost", type="character")
    result = card.to_prompt_text()
    assert result == "## Ghost"


def test_to_profile_text_renders_features_without_name_or_memory():
    card = CharacterCard(
        id="c", name="Ghost", type="character",
        features={"appearance": "Tall and pale.", "traits": ["Brave"]},
        memory=["Encountered a stranger."],
    )

    result = card.to_profile_text()

    assert result == "### Appearance\nTall and pale.\n### Traits\n- Brave"


def test_to_prompt_text_full_output_unchanged():
    card = CharacterCard(
        id="c", name="Ghost", type="character",
        features={"appearance": "Tall and pale."},
        memory=["Encountered a stranger."],
    )

    result = card.to_prompt_text()

    assert result == "## Ghost\n### Appearance\nTall and pale.\n### Memory\n- Encountered a stranger."


def test_scene_description():
    desc = SceneDescription(
        general_scene_guide="Guide text.",
        writing_style="Stark and physical.",
    )
    assert desc.general_scene_guide == "Guide text."


def test_scene_metadata():
    meta = SceneMetadata(
        id=1,
        story_id="8fa93a9e-8dad-4fcb-b9cf-8e39f1707ec8",
        character_ids=["mila", "bun"],
        user_character_id="max",
        finished=False,
        scene_description=SceneDescription(
            general_scene_guide="Guide.",
            writing_style="Style.",
        ),
    )
    assert meta.scene_summary is None
    assert meta.character_ids == ["mila", "bun"]
    assert meta.user_character_id == "max"


def test_scene_metadata_context_defaults_none():
    meta = SceneMetadata(
        id=1,
        story_id="abc",
        character_ids=["mila"],
        user_character_id="max",
        finished=False,
        scene_description=SceneDescription(
            general_scene_guide="G.", writing_style="S."
        ),
    )
    assert meta.context is None


def test_scene_metadata_with_context():
    meta = SceneMetadata(
        id=1,
        story_id="abc",
        character_ids=["mila"],
        user_character_id="max",
        finished=False,
        scene_description=SceneDescription(
            general_scene_guide="G.", writing_style="S."
        ),
        context=["Context line one.", "Context line two."],
    )
    assert meta.context == ["Context line one.", "Context line two."]


def test_scene_metadata_with_summary():
    meta = SceneMetadata(
        id=1,
        story_id="abc",
        character_ids=["mila"],
        user_character_id="max",
        finished=True,
        scene_description=SceneDescription(
            general_scene_guide="G.", writing_style="S."
        ),
        scene_summary=["Summary line one.", "Summary line two."],
    )
    assert meta.scene_summary == ["Summary line one.", "Summary line two."]


def test_message_valid():
    msg = Message(id=1, role="assistant", content="Hello.")
    assert msg.role == "assistant"


def test_message_user_role():
    msg = Message(id=2, role="user", content="Hi.")
    assert msg.role == "user"


def test_message_invalid_role_raises():
    with pytest.raises(ValidationError):
        Message(id=3, role="narrator", content="Narration.")


# ---------------------------------------------------------------------------
# Character-driven messages
# ---------------------------------------------------------------------------


def test_character_driven_domain_models_construct_from_storage_models():
    storage_input = CharacterDrivenInputYaml(
        action="Warn the captain.",
        author="navigator",
        guidance="Mention the harbor master.",
    )
    storage_llm_data = CharacterDrivenLLMDataYaml(
        narrator_model_id="narrator-model",
        character_model_id="character-model",
    )
    storage_message = CharacterDrivenMessageYaml(
        id=2,
        input=storage_input,
        narration="The navigator warns the captain.",
        llm_data=storage_llm_data,
    )

    assert CharacterDrivenInput(**storage_input.model_dump()) == CharacterDrivenInput(
        author="navigator",
        action="Warn the captain.",
        guidance="Mention the harbor master.",
    )
    assert CharacterDrivenLLMData(
        **storage_llm_data.model_dump()
    ) == CharacterDrivenLLMData(
        narrator_model_id="narrator-model", character_model_id="character-model"
    )
    assert CharacterDrivenMessage(
        **storage_message.model_dump()
    ) == CharacterDrivenMessage(
        id=2,
        input=CharacterDrivenInput(
            author="navigator",
            action="Warn the captain.",
            guidance="Mention the harbor master.",
        ),
        narration="The navigator warns the captain.",
        llm_data=CharacterDrivenLLMData(
            narrator_model_id="narrator-model",
            character_model_id="character-model",
        ),
    )


def test_character_driven_input_renders_structured_action_fields():
    character_input = CharacterDrivenInput(
        author="navigator",
        action="Raises a lantern.",
        internal="The path is clear.",
        speech="Stay close.",
        tone="Wary",
    )

    assert character_input.render_character_action() == (
        "**INTERNAL:** The path is clear.\n"
        "**ACTION:** Raises a lantern.\n"
        "**SPEECH:** Stay close.\n"
        "**TONE:** Wary"
    )


def test_character_driven_input_preserves_legacy_action_rendering():
    character_input = CharacterDrivenInput(
        author="navigator",
        action="INTERNAL: old thought\nACTION: old action\nSPEECH: old words\nTONE: old tone",
    )

    assert character_input.render_character_action() == character_input.action


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"action": "  "}, None),
        ({"speech": None}, None),
        ({"internal": "  None  "}, "  None  "),
    ],
)
def test_character_turn_output_normalizes_only_blank_strings(fields, expected):
    output = CharacterTurnOutput(**fields)

    field = next(iter(fields))
    assert getattr(output, field) == expected


def test_character_turn_output_rejects_wrong_field_types():
    with pytest.raises(ValidationError):
        CharacterTurnOutput(action=12)


def test_character_turn_output_allows_omitted_fields():
    assert CharacterTurnOutput(action="Moves.") == CharacterTurnOutput(
        internal=None, action="Moves.", speech=None, tone=None
    )


def test_character_driven_input_renders_only_marked_structured_fields():
    character_input = CharacterDrivenInput(
        author="navigator",
        action=None,
        speech="Stay close.",
        character_action_format="structured",
    )

    assert character_input.render_character_action() == "**SPEECH:** Stay close."
    assert character_input.render_public_character_action() == "**SPEECH:** Stay close."


def test_character_driven_input_requires_marker_for_null_action():
    with pytest.raises(ValidationError):
        CharacterDrivenInput(author="navigator", action=None, speech="Stay close.")


def test_character_driven_input_rejects_empty_marked_turn():
    with pytest.raises(ValidationError):
        CharacterDrivenInput(
            author="navigator",
            action=None,
            speech=" ",
            character_action_format="structured",
        )


@pytest.mark.parametrize(
    ("author", "user_character_id", "expected"),
    [
        (None, "captain", "player"),
        ("captain", "captain", "player"),
        ("navigator", "captain", "character"),
        (None, None, "player"),
        ("navigator", None, "character"),
    ],
)
def test_get_character_driven_turn_type(author, user_character_id, expected):
    scene_metadata = SceneMetadata(
        id=1,
        story_id="story-1",
        character_ids=["navigator"],
        user_character_id=user_character_id,
        finished=False,
        scene_description=SceneDescription(
            general_scene_guide="Guide.",
            writing_style="Style.",
        ),
    )

    assert get_character_driven_turn_type(author, scene_metadata) == expected


# ---------------------------------------------------------------------------
# LLM usage
# ---------------------------------------------------------------------------


def test_llm_usage_contains_complete_scene_record():
    usage = LLMUsage(
        id=UUID("f58ec747-7004-4d2c-b749-67b8f0c2e845"),
        operation="scene_reply",
        model_id="default",
        provider_model_id="provider-model",
        provider_created=1739928524,
        duration_ms=1243,
        usage=TokenUsage(prompt_tokens=612, completion_tokens=146, total_tokens=758),
        cost_usd=0.00042,
        scene_id=2,
        message_id=17,
    )

    assert usage.model_dump(mode="json") == {
        "id": "f58ec747-7004-4d2c-b749-67b8f0c2e845",
        "operation": "scene_reply",
        "model_id": "default",
        "provider_model_id": "provider-model",
        "provider_created": 1739928524,
        "duration_ms": 1243,
        "usage": {"prompt_tokens": 612, "completion_tokens": 146, "total_tokens": 758},
        "cost_usd": 0.00042,
        "scene_id": 2,
        "message_id": 17,
        "step_id": None,
        "character_id": None,
    }


def test_llm_usage_accepts_choice_reference_without_scene_reference():
    usage = LLMUsage(
        id=UUID("f58ec747-7004-4d2c-b749-67b8f0c2e846"),
        operation="choice_generation",
        model_id="default",
        provider_model_id="provider-model",
        provider_created=1739928524,
        duration_ms=1243,
        usage=TokenUsage(prompt_tokens=10, completion_tokens=20, total_tokens=30),
        step_id=3,
    )

    assert usage.step_id == 3


def test_llm_usage_rejects_missing_choice_reference():
    with pytest.raises(ValidationError):
        LLMUsage(
            id=UUID("f58ec747-7004-4d2c-b749-67b8f0c2e847"),
            operation="choice_generation",
            model_id="default",
            provider_model_id="provider-model",
            provider_created=1739928524,
            duration_ms=1243,
            usage=TokenUsage(prompt_tokens=10, completion_tokens=20, total_tokens=30),
        )


@pytest.mark.parametrize(
    ("operation", "references"),
    [
        ("character_action", {"scene_id": 1, "message_id": 2, "character_id": "navigator"}),
        ("narration", {"scene_id": 1, "message_id": 2}),
        ("character_memory_update", {"scene_id": 1, "character_id": "navigator"}),
    ],
)
def test_llm_usage_accepts_character_driven_references(operation, references):
    usage = LLMUsage(
        id=UUID("f58ec747-7004-4d2c-b749-67b8f0c2e850"),
        operation=operation,
        model_id="default",
        provider_model_id="provider-model",
        provider_created=1739928524,
        duration_ms=1243,
        usage=TokenUsage(prompt_tokens=10, completion_tokens=20, total_tokens=30),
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
def test_llm_usage_rejects_invalid_character_driven_references(operation, references):
    with pytest.raises(ValidationError):
        LLMUsage(
            id=UUID("f58ec747-7004-4d2c-b749-67b8f0c2e851"),
            operation=operation,
            model_id="default",
            provider_model_id="provider-model",
            provider_created=1739928524,
            duration_ms=1243,
            usage=TokenUsage(prompt_tokens=10, completion_tokens=20, total_tokens=30),
            **references,
        )


# ---------------------------------------------------------------------------
# Choice
# ---------------------------------------------------------------------------


def test_choice_fields():
    c = Choice(action="Step into the fog", consequence="A figure emerges")
    assert c.action == "Step into the fog"
    assert c.consequence == "A figure emerges"


def test_choice_missing_field_raises():
    with pytest.raises(ValidationError):
        Choice(action="only action")


# ---------------------------------------------------------------------------
# Step
# ---------------------------------------------------------------------------


def test_step_with_incoming_choice():
    step = Step(
        id=2,
        incoming_choice=Choice(action="Run", consequence="You escape"),
        text="You flee into the night.",
        choices=[],
    )
    assert step.incoming_choice.action == "Run"
    assert step.choices == []


def test_step_first_step_no_incoming_choice():
    step = Step(
        id=1,
        incoming_choice=None,
        text="The harbor fog rolled in.",
        choices=[Choice(action="Enter fog", consequence="Mystery deepens")],
    )
    assert step.incoming_choice is None
    assert len(step.choices) == 1


def test_step_choices_list():
    choices = [
        Choice(action="A", consequence="Outcome A"),
        Choice(action="B", consequence="Outcome B"),
    ]
    step = Step(id=1, incoming_choice=None, text="Intro.", choices=choices)
    assert len(step.choices) == 2


# ---------------------------------------------------------------------------
# ChoiceDrivenStoryMeta
# ---------------------------------------------------------------------------


def test_choice_driven_story_meta():
    meta = ChoiceDrivenStoryMeta(
        id="abc",
        title="Test Story",
        writing_style="Dark and suspenseful",
        plot_directions=["Romance", "Betrayal"],
        user_character_id="john",
        character_ids=["john"],
    )
    assert meta.writing_style == "Dark and suspenseful"
    assert meta.plot_directions == ["Romance", "Betrayal"]
    assert meta.user_character_id == "john"
    assert meta.character_ids == ["john"]


def test_choice_driven_story_meta_empty_plot_directions():
    meta = ChoiceDrivenStoryMeta(
        id="abc",
        title="Test",
        writing_style="Lyrical",
        plot_directions=[],
        user_character_id="john",
        character_ids=[],
    )
    assert meta.plot_directions == []
