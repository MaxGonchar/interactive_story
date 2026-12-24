from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.exceptions import NoStepsError
from app.llm.models import LLMCompletion
from app.models.domain import CharacterCard, Choice, ChoiceDrivenStoryMeta, Step, TokenUsage
from app.services.choice_driven_play_service import ChoiceDrivenPlayService
from tests.factories import make_step

_STORY_ID = "story-1"

_CHOICE_A = Choice(action="Act A", consequence="Con A")
_CHOICE_B = Choice(action="Act B", consequence="Con B")
_CHOICE_C = Choice(action="Act C", consequence="Con C")
_CHOICE_D = Choice(action="Act D", consequence="Con D")

_META = ChoiceDrivenStoryMeta(
    id=_STORY_ID,
    title="Test Story",
    writing_style="terse",
    plot_directions=["direction-1", "direction-2"],
    user_character_id="c1",
    character_ids=["c1", "c2"],
)

_USER_CHARACTER = CharacterCard(id="c1", name="Hero", type="character")
_SUPPORTING_CHARACTERS = [
    CharacterCard(id="c2", name="Guide", type="character")
]


def make_steps(n: int = 3) -> list[Step]:
    return [make_step(i + 1) for i in range(n)]


def make_service(
    meta: ChoiceDrivenStoryMeta = _META,
    steps: list[Step] | None = None,
    choice_engine_client: MagicMock | None = None,
    story_engine_client: MagicMock | None = None,
    usage_repository=None,
) -> tuple[ChoiceDrivenPlayService, MagicMock, MagicMock]:
    if usage_repository is None:
        usage_repository = AsyncMock()

    if steps is None:
        steps = make_steps()

    repo = MagicMock()
    repo.get_story_meta = AsyncMock(return_value=meta)
    repo.get_history = AsyncMock(return_value=steps)
    repo.append_step = AsyncMock()
    repo.update_step_choices = AsyncMock()
    repo.update_step_text = AsyncMock()
    repo.truncate_from = AsyncMock()

    character_repo = MagicMock()
    character_repo.get_character = AsyncMock(return_value=_USER_CHARACTER)
    character_repo.get_characters = AsyncMock(return_value=_SUPPORTING_CHARACTERS)

    if choice_engine_client is None:
        choice_engine_client = MagicMock()
        choice_engine_client.invoke = AsyncMock(return_value=make_completion("", []))
    if story_engine_client is None:
        story_engine_client = MagicMock()
        story_engine_client.invoke = AsyncMock(return_value=make_completion("", None))

    service = ChoiceDrivenPlayService(
        repo=repo,
        character_repo=character_repo,
        choice_engine_client=choice_engine_client,
        story_engine_client=story_engine_client,
        usage_repository=usage_repository,
    )
    return service, repo, character_repo


def make_completion(content: str, result) -> LLMCompletion:
    return LLMCompletion(
        content=content,
        model_id="choice-model",
        provider_model_id="provider-choice",
        provider_created=1700000002,
        duration_ms=300,
        usage=TokenUsage(prompt_tokens=30, completion_tokens=8, total_tokens=38),
        result=result,
    )


# ---------------------------------------------------------------------------
# get_play_state
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_play_state_returns_history():
    steps = make_steps(3)
    service, repo, _ = make_service(steps=steps)

    result = await service.get_play_state(_STORY_ID)

    repo.get_history.assert_awaited_once_with(_STORY_ID)
    assert result == steps


# ---------------------------------------------------------------------------
# get_story_state
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_story_state_returns_meta_and_history():
    steps = make_steps(3)
    service, repo, _ = make_service(steps=steps)

    result = await service.get_story_state(_STORY_ID)

    repo.get_story_meta.assert_awaited_once_with(_STORY_ID)
    repo.get_history.assert_awaited_once_with(_STORY_ID)
    assert result == (_META, steps)


# ---------------------------------------------------------------------------
# generate_choices
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_generate_choices_invokes_client_once_per_direction():
    steps = make_steps(3)
    mock_client = MagicMock()
    mock_client.invoke = AsyncMock(return_value=make_completion("", [_CHOICE_A, _CHOICE_B]))
    service, repo, _ = make_service(steps=steps, choice_engine_client=mock_client)

    result = await service.generate_choices(_STORY_ID)

    # invoke called once per plot direction, on the same injected client
    assert mock_client.invoke.await_count == len(_META.plot_directions)
    # results are flattened: 2 directions × 2 choices = 4
    assert len(result) == 4


@pytest.mark.asyncio
async def test_generate_choices_passes_separated_character_context_to_client():
    steps = make_steps(2)
    mock_client = MagicMock()
    mock_client.invoke = AsyncMock(return_value=make_completion("", [_CHOICE_A]))
    service, _, _ = make_service(steps=steps, choice_engine_client=mock_client)

    await service.generate_choices(_STORY_ID)

    for call in mock_client.invoke.call_args_list:
        assert call.kwargs["user_character"] == _USER_CHARACTER
        assert call.kwargs["supporting_characters"] == _SUPPORTING_CHARACTERS


@pytest.mark.asyncio
async def test_generate_choices_persists_to_latest_step():
    steps = make_steps(3)
    mock_client = MagicMock()
    mock_client.invoke = AsyncMock(return_value=make_completion("", [_CHOICE_A]))
    service, repo, _ = make_service(steps=steps, choice_engine_client=mock_client)

    choices = await service.generate_choices(_STORY_ID)

    repo.update_step_choices.assert_awaited_once_with(_STORY_ID, steps[-1].id, choices)


@pytest.mark.asyncio
async def test_generate_choices_passes_full_story_text():
    steps = make_steps(3)

    captured_texts: list[str] = []
    mock_client = MagicMock()

    async def capture_invoke(
        text: str, plot_direction: str, user_character, supporting_characters
    ) -> LLMCompletion:
        captured_texts.append(text)
        return make_completion("", [_CHOICE_A])

    mock_client.invoke = capture_invoke
    service, repo, _ = make_service(steps=steps, choice_engine_client=mock_client)

    await service.generate_choices(_STORY_ID)

    expected = "\n\n".join(s.text for s in steps)
    assert all(t == expected for t in captured_texts)


@pytest.mark.asyncio
async def test_generate_choices_excludes_user_character_from_supporting_ids():
    mock_client = MagicMock()
    mock_client.invoke = AsyncMock(return_value=make_completion("", [_CHOICE_A]))
    service, _, character_repo = make_service(steps=make_steps(2), choice_engine_client=mock_client)

    await service.generate_choices(_STORY_ID)

    character_repo.get_character.assert_awaited_once_with(_STORY_ID, "c1")
    character_repo.get_characters.assert_awaited_once_with(_STORY_ID, ["c2"])


@pytest.mark.asyncio
async def test_generate_choices_raises_when_no_steps():
    service, _, _ = make_service(steps=[])

    with pytest.raises(NoStepsError):
        await service.generate_choices(_STORY_ID)


@pytest.mark.asyncio
async def test_generate_choices_records_one_usage_entry_per_parallel_call():
    usage_repository = MagicMock()
    usage_repository.append = AsyncMock()
    mock_client = MagicMock()
    mock_client.invoke = AsyncMock(
        side_effect=[
            make_completion("first", [_CHOICE_A]),
            make_completion("second", [_CHOICE_B]),
        ]
    )
    service, _, _ = make_service(
        choice_engine_client=mock_client,
        usage_repository=usage_repository,
    )

    result = await service.generate_choices(_STORY_ID)

    assert result == [_CHOICE_A, _CHOICE_B]
    assert usage_repository.append.await_count == 2
    recorded = [call.args[1] for call in usage_repository.append.await_args_list]
    assert [usage.operation for usage in recorded] == [
        "choice_generation",
        "choice_generation",
    ]
    assert [usage.step_id for usage in recorded] == [3, 3]


# ---------------------------------------------------------------------------
# regenerate_choices
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_regenerate_choices_clears_then_generates():
    steps = make_steps(3)

    mock_client = MagicMock()

    call_order: list[str] = []

    async def track_clear(story_id: str, step_id: int, choices: list) -> None:
        call_order.append("clear")

    async def track_generate(text: str, plot_direction: str, user_character, supporting_characters) -> LLMCompletion:
        call_order.append("generate")
        return make_completion("", [_CHOICE_A])

    mock_client.invoke = track_generate
    service, repo, _ = make_service(steps=steps, choice_engine_client=mock_client)
    repo.update_step_choices.side_effect = track_clear

    await service.regenerate_choices(_STORY_ID)

    # clear must happen before generate
    assert call_order[0] == "clear"
    assert "generate" in call_order
    # First call clears existing choices
    first_call = repo.update_step_choices.call_args_list[0]
    assert first_call.args == (_STORY_ID, steps[-1].id, [])


@pytest.mark.asyncio
async def test_regenerate_choices_raises_when_no_steps():
    service, _, _ = make_service(steps=[])

    with pytest.raises(NoStepsError):
        await service.regenerate_choices(_STORY_ID)


# ---------------------------------------------------------------------------
# select_choice
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_select_choice_appends_new_step():
    steps = make_steps(3)
    mock_engine = MagicMock()
    mock_engine.invoke = AsyncMock(return_value=make_completion("New paragraph text.", None))
    service, repo, _ = make_service(steps=steps, story_engine_client=mock_engine)

    result = await service.select_choice(_STORY_ID, _CHOICE_A)

    repo.append_step.assert_awaited_once()
    appended: Step = repo.append_step.call_args.args[1]
    assert appended.id == steps[-1].id + 1
    assert appended.incoming_choice == _CHOICE_A
    assert appended.text == "New paragraph text."
    assert appended.choices == []
    assert result == appended


@pytest.mark.asyncio
async def test_select_choice_records_story_generation_usage():
    usage_repository = MagicMock()
    usage_repository.append = AsyncMock()
    mock_engine = MagicMock()
    mock_engine.invoke = AsyncMock(
        return_value=make_completion("New paragraph text.", None)
    )
    service, _, _ = make_service(
        story_engine_client=mock_engine,
        usage_repository=usage_repository,
    )

    await service.select_choice(_STORY_ID, _CHOICE_A)

    usage_repository.append.assert_awaited_once()
    story_id, usage = usage_repository.append.call_args.args
    assert story_id == _STORY_ID
    assert usage.operation == "story_generation"
    assert usage.model_id == "choice-model"
    assert usage.scene_id is None
    assert usage.step_id is None


@pytest.mark.asyncio
async def test_select_choice_passes_action_and_consequence():
    steps = make_steps(3)
    mock_engine = MagicMock()
    mock_engine.invoke = AsyncMock(return_value=make_completion("reply", None))
    service, repo, _ = make_service(steps=steps, story_engine_client=mock_engine)

    await service.select_choice(_STORY_ID, _CHOICE_A)

    mock_engine.invoke.assert_awaited_once()
    _, action_arg, consequence_arg = mock_engine.invoke.call_args.args
    assert action_arg == _CHOICE_A.action
    assert consequence_arg == _CHOICE_A.consequence


@pytest.mark.asyncio
async def test_select_choice_passes_separated_character_context_to_story_engine():
    mock_engine = MagicMock()
    mock_engine.invoke = AsyncMock(return_value=make_completion("reply", None))
    service, _, _ = make_service(steps=make_steps(3), story_engine_client=mock_engine)

    await service.select_choice(_STORY_ID, _CHOICE_A)

    mock_engine.invoke.assert_awaited_once()
    assert mock_engine.invoke.call_args.kwargs == {
        "user_character": _USER_CHARACTER,
        "supporting_characters": _SUPPORTING_CHARACTERS,
        "writing_style": _META.writing_style,
    }


@pytest.mark.asyncio
async def test_select_choice_uses_last_10_paragraphs():
    # 12 steps — only the last 10 should be passed to StoryEngineClient
    steps = make_steps(12)

    captured_story_text: list[str] = []
    mock_engine = MagicMock()

    async def capture(
        story_text: str, action: str, consequence: str, user_character, supporting_characters, writing_style
    ) -> LLMCompletion:
        captured_story_text.append(story_text)
        return make_completion("reply", None)

    mock_engine.invoke = capture
    service, repo, _ = make_service(steps=steps, story_engine_client=mock_engine)

    await service.select_choice(_STORY_ID, _CHOICE_A)

    expected = "\n\n".join(s.text for s in steps[-10:])
    assert captured_story_text[0] == expected


@pytest.mark.asyncio
async def test_select_choice_window_not_exceeded_when_fewer_than_10_steps():
    steps = make_steps(3)

    captured_story_text: list[str] = []
    mock_engine = MagicMock()

    async def capture(
        story_text: str, action: str, consequence: str, user_character, supporting_characters, writing_style
    ) -> LLMCompletion:
        captured_story_text.append(story_text)
        return make_completion("reply", None)

    mock_engine.invoke = capture
    service, repo, _ = make_service(steps=steps, story_engine_client=mock_engine)

    await service.select_choice(_STORY_ID, _CHOICE_A)

    expected = "\n\n".join(s.text for s in steps)
    assert captured_story_text[0] == expected


# ---------------------------------------------------------------------------
# edit_step_text
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_edit_step_text_delegates_and_returns_updated_step():
    steps = make_steps(3)
    target = steps[1]
    service, repo, _ = make_service(steps=steps)

    result = await service.edit_step_text(_STORY_ID, target.id, "Updated text.")

    repo.update_step_text.assert_awaited_once_with(_STORY_ID, target.id, "Updated text.")
    assert result.id == target.id


# ---------------------------------------------------------------------------
# return_to_step
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_return_to_step_delegates_truncate_and_returns_step_id():
    steps = make_steps(3)
    service, repo, _ = make_service(steps=steps)

    result = await service.return_to_step(_STORY_ID, step_id=2)

    repo.truncate_from.assert_awaited_once_with(_STORY_ID, 2)
    assert result == 2
