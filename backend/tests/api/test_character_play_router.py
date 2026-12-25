from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import (
    get_character_driven_scene_creation_service,
    get_character_driven_scene_finish_service,
    get_character_driven_scene_item_service,
    get_character_driven_scene_memory_service,
    get_character_driven_scene_query_service,
    get_character_driven_scene_summary_service,
    get_character_driven_scene_turn_service,
)
from app.exceptions import (
    ActiveSceneExistsError,
    CharacterNotInSceneError,
    CharacterNotParticipantError,
    InvalidCharacterMemoryUpdatesError,
    InvalidModelError,
    InvalidSceneParticipantsError,
    ItemNotReplaceableError,
    LLMError,
    NotFoundError,
    NotLastItemError,
    OpeningItemNotDeletableError,
    SceneFinishedError,
)
from app.main import app
from app.models.domain import (
    CharacterDrivenInput,
    CharacterDrivenLLMData,
    CharacterDrivenMessage,
)
from app.api.routers.character_play import map_character_driven_item
from tests.factories import make_creation_service, make_scene_metadata

_STORY_ID = "8fa93a9e-8dad-4fcb-b9cf-8e39f1707ec8"
_URL = f"/api/stories/{_STORY_ID}/character-play/scenes"

_VALID_PAYLOAD = {
    "user_character_id": None,
    "character_ids": ["navigator", "harbor_guard"],
    "context": ["The ship has reached the harbor."],
    "general_scene_guide": "Keep tension rising.",
    "writing_style": "Cinematic and concise.",
    "first_message": "A bell rings through the fog.",
    "character_model_id": "character-model",
    "narrator_model_id": "narrator-model",
}

_CHARACTER_TURN_PAYLOAD = {
    "actor": {"type": "character", "character_id": "c1"},
    "guidance": "",
    "character_model_id": "character-model",
    "narrator_model_id": "narrator-model",
}

_FINISH_URL = f"{_URL}/1/finish"
_FINISH_PAYLOAD = {
    "scene_summary": ["The crew uncovered a betrayal."],
    "character_memory_updates": {
        "navigator": ["The harbor master cannot be trusted."],
        "hero": [],
    },
}


# --- POST /character-play/scenes ---


def test_create_scene_success():
    svc = make_creation_service()
    app.dependency_overrides[get_character_driven_scene_creation_service] = lambda: svc

    resp = TestClient(app).post(_URL, json=_VALID_PAYLOAD)

    assert resp.status_code == 201
    assert resp.json() == {"data": {"id": 3, "finished": False}}
    svc.create.assert_awaited_once_with(
        story_id=_STORY_ID,
        user_character_id=None,
        character_ids=["navigator", "harbor_guard"],
        context=["The ship has reached the harbor."],
        general_scene_guide="Keep tension rising.",
        writing_style="Cinematic and concise.",
        first_message="A bell rings through the fog.",
        character_model_id="character-model",
        narrator_model_id="narrator-model",
    )


@pytest.mark.parametrize(
    "exc,status,code",
    [
        (NotFoundError("Character 'x' not found"), 404, "not_found"),
        (ActiveSceneExistsError(), 409, "active_scene_exists"),
        (InvalidModelError(), 422, "validation_error"),
        (InvalidSceneParticipantsError("World cannot be the player character"), 422, "validation_error"),
    ],
)
def test_create_scene_domain_errors(exc, status, code):
    svc = make_creation_service(side_effect=exc)
    app.dependency_overrides[get_character_driven_scene_creation_service] = lambda: svc

    resp = TestClient(app).post(_URL, json=_VALID_PAYLOAD)

    assert resp.status_code == status
    assert resp.json() == {"error": {"code": code, "message": exc.message}}


@pytest.mark.parametrize(
    "override",
    [
        {"character_ids": ["navigator", "navigator"]},
        {"user_character_id": "navigator"},
        {"context": []},
        {"context": [""]},
        {"general_scene_guide": ""},
        {"writing_style": ""},
        {"first_message": ""},
        {"first_message": "x" * 4001},
        {"character_model_id": ""},
        {"narrator_model_id": ""},
    ],
)
def test_create_scene_invalid_payload(override):
    svc = make_creation_service()
    app.dependency_overrides[get_character_driven_scene_creation_service] = lambda: svc

    resp = TestClient(app).post(_URL, json={**_VALID_PAYLOAD, **override})

    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"
    svc.create.assert_not_awaited()


def test_create_scene_missing_model_id():
    svc = make_creation_service()
    app.dependency_overrides[get_character_driven_scene_creation_service] = lambda: svc
    payload = {k: v for k, v in _VALID_PAYLOAD.items() if k != "narrator_model_id"}

    resp = TestClient(app).post(_URL, json=payload)

    assert resp.status_code == 422


# --- Character-driven item mapping ---


def test_map_character_driven_item_maps_player_item():
    metadata = make_scene_metadata()
    message = CharacterDrivenMessage(
        id=2,
        input=CharacterDrivenInput(author="max", action="I search the pier."),
        narration="A lantern swings above the water.",
        llm_data=CharacterDrivenLLMData(
            character_model_id=None, narrator_model_id="narrator-model"
        ),
    )

    item = map_character_driven_item(message, metadata)

    assert item.model_dump() == {
        "id": 2,
        "actor": {"type": "player"},
        "input": {"action": "I search the pier."},
        "character_action": None,
        "narration": "A lantern swings above the water.",
        "llm_data": {
            "character_model_id": None,
            "narrator_model_id": "narrator-model",
        },
    }


def test_map_character_driven_item_maps_character_item():
    metadata = make_scene_metadata()
    legacy_action = (
        "INTERNAL: The path is clear.\n"
        "ACTION: The navigator warns the captain.\n"
        'SPEECH: "Stay close."\n'
        "TONE: Wary"
    )
    message = CharacterDrivenMessage(
        id=3,
        input=CharacterDrivenInput(
            author="c1", action=legacy_action, guidance="Warn her."
        ),
        narration="The navigator leans closer.",
        llm_data=CharacterDrivenLLMData(
            character_model_id="character-model", narrator_model_id="narrator-model"
        ),
    )

    item = map_character_driven_item(message, metadata)

    assert item.model_dump() == {
        "id": 3,
        "actor": {"type": "character", "character_id": "c1"},
        "input": {"guidance": "Warn her."},
        "character_action": legacy_action,
        "narration": "The navigator leans closer.",
        "llm_data": {
            "character_model_id": "character-model",
            "narrator_model_id": "narrator-model",
        },
    }


def test_map_character_driven_item_renders_structured_action_without_exposing_internal():
    metadata = make_scene_metadata()
    message = CharacterDrivenMessage(
        id=3,
        input=CharacterDrivenInput(
            author="c1",
            action="Raises a lantern.",
            guidance="Warn her.",
            internal="The path is clear.",
            speech="Stay close.",
            tone="Wary",
        ),
        narration="The navigator raises a lantern.",
        llm_data=CharacterDrivenLLMData(
            character_model_id="character-model", narrator_model_id="narrator-model"
        ),
    )

    item = map_character_driven_item(message, metadata)

    assert item.model_dump() == {
        "id": 3,
        "actor": {"type": "character", "character_id": "c1"},
        "input": {"guidance": "Warn her."},
        "character_action": (
            "**INTERNAL:** The path is clear.\n"
            "**ACTION:** Raises a lantern.\n"
            "**SPEECH:** Stay close.\n"
            "**TONE:** Wary"
        ),
        "narration": "The navigator raises a lantern.",
        "llm_data": {
            "character_model_id": "character-model",
            "narrator_model_id": "narrator-model",
        },
    }


def test_map_character_driven_item_renders_only_available_marked_fields():
    metadata = make_scene_metadata()
    message = CharacterDrivenMessage(
        id=4,
        input=CharacterDrivenInput(
            author="c1",
            action=None,
            speech="Stay close.",
            character_action_format="structured",
        ),
        narration="The navigator whispers.",
        llm_data=CharacterDrivenLLMData(
            character_model_id="character-model", narrator_model_id="narrator-model"
        ),
    )

    item = map_character_driven_item(message, metadata)

    assert item.model_dump() == {
        "id": 4,
        "actor": {"type": "character", "character_id": "c1"},
        "input": {"guidance": None},
        "character_action": "**SPEECH:** Stay close.",
        "narration": "The navigator whispers.",
        "llm_data": {
            "character_model_id": "character-model",
            "narrator_model_id": "narrator-model",
        },
    }


def test_map_character_driven_opening_item_keeps_nulls():
    metadata = make_scene_metadata()
    message = CharacterDrivenMessage(
        id=1,
        input=None,
        narration="A bell rings through the fog.",
        llm_data=CharacterDrivenLLMData(
            character_model_id="character-model", narrator_model_id="narrator-model"
        ),
    )

    item = map_character_driven_item(message, metadata)

    assert item.model_dump() == {
        "id": 1,
        "actor": None,
        "input": None,
        "character_action": None,
        "narration": "A bell rings through the fog.",
        "llm_data": {
            "character_model_id": "character-model",
            "narrator_model_id": "narrator-model",
        },
    }


# --- GET /character-play/scenes/{scene_id} ---


def test_get_scene_success_returns_full_character_driven_shape():
    metadata = make_scene_metadata(
        context=["Previously...", "And then..."]
    ).model_copy(update={"user_character_id": None})
    messages = [
        CharacterDrivenMessage(
            id=1,
            input=None,
            narration="A bell rings through the fog.",
            llm_data=CharacterDrivenLLMData(
                character_model_id="character-model", narrator_model_id="narrator-model"
            ),
        ),
        CharacterDrivenMessage(
            id=2,
            input=CharacterDrivenInput(author=None, action="I search the pier."),
            narration="A lantern swings above the water.",
            llm_data=CharacterDrivenLLMData(
                character_model_id=None, narrator_model_id="narrator-model"
            ),
        ),
        CharacterDrivenMessage(
            id=3,
            input=CharacterDrivenInput(
                author="c1", action="The navigator warns the captain.", guidance="Warn her."
            ),
            narration="The navigator leans closer.",
            llm_data=CharacterDrivenLLMData(
                character_model_id="character-model", narrator_model_id="narrator-model"
            ),
        ),
    ]
    svc = MagicMock()
    svc.get_scene = AsyncMock(return_value=(metadata, messages))
    app.dependency_overrides[get_character_driven_scene_query_service] = lambda: svc

    resp = TestClient(app).get(f"/api/stories/{_STORY_ID}/character-play/scenes/1")

    assert resp.status_code == 200
    assert resp.json() == {
        "data": {
            "id": 1,
            "finished": False,
            "user_character_id": None,
            "character_ids": ["c1"],
            "scene_description": {
                "general_scene_guide": "Guide text.",
                "writing_style": "Descriptive.",
            },
            "context": ["Previously...", "And then..."],
            "scene_summary": None,
            "items": [
                {
                    "id": 1,
                    "actor": None,
                    "input": None,
                    "character_action": None,
                    "narration": "A bell rings through the fog.",
                    "llm_data": {
                        "character_model_id": "character-model",
                        "narrator_model_id": "narrator-model",
                    },
                },
                {
                    "id": 2,
                    "actor": {"type": "player"},
                    "input": {"action": "I search the pier."},
                    "character_action": None,
                    "narration": "A lantern swings above the water.",
                    "llm_data": {
                        "character_model_id": None,
                        "narrator_model_id": "narrator-model",
                    },
                },
                {
                    "id": 3,
                    "actor": {"type": "character", "character_id": "c1"},
                    "input": {"guidance": "Warn her."},
                    "character_action": "The navigator warns the captain.",
                    "narration": "The navigator leans closer.",
                    "llm_data": {
                        "character_model_id": "character-model",
                        "narrator_model_id": "narrator-model",
                    },
                },
            ],
        }
    }
    svc.get_scene.assert_awaited_once_with(_STORY_ID, 1)


@pytest.mark.parametrize("missing", ["story", "scene"])
def test_get_scene_not_found_returns_404(missing):
    svc = MagicMock()
    svc.get_scene = AsyncMock(side_effect=NotFoundError(f"{missing} not found"))
    app.dependency_overrides[get_character_driven_scene_query_service] = lambda: svc

    resp = TestClient(app).get(f"/api/stories/{_STORY_ID}/character-play/scenes/1")

    assert resp.status_code == 404
    assert resp.json() == {
        "error": {"code": "not_found", "message": f"{missing} not found"}
    }


# --- POST /character-play/scenes/{scene_id}/turns ---

_TURN_URL = f"{_URL}/1/turns"

_PLAYER_TURN_PAYLOAD = {
    "actor": {"type": "player"},
    "action": "I look for the nearest light source.",
    "character_model_id": "character-model",
    "narrator_model_id": "narrator-model",
}


def _make_turn_service(
    side_effect: Exception | None = None,
    message: CharacterDrivenMessage | None = None,
) -> MagicMock:
    svc = MagicMock()
    message = message or CharacterDrivenMessage(
        id=2,
        input=CharacterDrivenInput(author="max", action="I look for light."),
        narration="A lantern flickers.",
        llm_data=CharacterDrivenLLMData(
            character_model_id=None, narrator_model_id="narrator-model"
        ),
    )
    svc.submit_turn = (
        AsyncMock(side_effect=side_effect)
        if side_effect is not None
        else AsyncMock(return_value=(make_scene_metadata(), message))
    )
    svc.replace_turn = (
        AsyncMock(side_effect=side_effect)
        if side_effect is not None
        else AsyncMock(return_value=(make_scene_metadata(), message))
    )
    return svc


def test_submit_player_turn_success():
    svc = _make_turn_service()
    app.dependency_overrides[get_character_driven_scene_turn_service] = lambda: svc

    resp = TestClient(app).post(_TURN_URL, json=_PLAYER_TURN_PAYLOAD)

    assert resp.status_code == 200
    assert resp.json() == {
        "data": {
            "id": 2,
            "actor": {"type": "player"},
            "input": {"action": "I look for light."},
            "character_action": None,
            "narration": "A lantern flickers.",
            "llm_data": {
                "character_model_id": None,
                "narrator_model_id": "narrator-model",
            },
        }
    }
    svc.submit_turn.assert_awaited_once()
    assert svc.submit_turn.await_args.args[:2] == (_STORY_ID, 1)


def test_submit_character_turn_success():
    message = CharacterDrivenMessage(
        id=2,
        input=CharacterDrivenInput(
            author="c1", action="ACTION: She raises the lantern.", guidance=""
        ),
        narration="The lantern cuts through the fog.",
        llm_data=CharacterDrivenLLMData(
            character_model_id="character-model",
            narrator_model_id="narrator-model",
        ),
    )
    svc = _make_turn_service(message=message)
    app.dependency_overrides[get_character_driven_scene_turn_service] = lambda: svc

    resp = TestClient(app).post(_TURN_URL, json=_CHARACTER_TURN_PAYLOAD)

    assert resp.status_code == 200
    assert resp.json() == {
        "data": {
            "id": 2,
            "actor": {"type": "character", "character_id": "c1"},
            "input": {"guidance": ""},
            "character_action": "ACTION: She raises the lantern.",
            "narration": "The lantern cuts through the fog.",
            "llm_data": {
                "character_model_id": "character-model",
                "narrator_model_id": "narrator-model",
            },
        }
    }
    svc.submit_turn.assert_awaited_once()


@pytest.mark.parametrize(
    "payload",
    [
        {**_PLAYER_TURN_PAYLOAD, "action": ""},
        {key: v for key, v in _PLAYER_TURN_PAYLOAD.items() if key != "action"},
        {**_PLAYER_TURN_PAYLOAD, "guidance": "Be careful"},
        {key: v for key, v in _PLAYER_TURN_PAYLOAD.items() if key != "character_model_id"},
        {key: v for key, v in _PLAYER_TURN_PAYLOAD.items() if key != "narrator_model_id"},
        {**_PLAYER_TURN_PAYLOAD, "actor": {"type": "unknown"}},
        {key: v for key, v in _PLAYER_TURN_PAYLOAD.items() if key != "actor"},
        {
            **_CHARACTER_TURN_PAYLOAD,
            "actor": {"type": "character"},
        },
        {**_CHARACTER_TURN_PAYLOAD, "action": "Only player turns accept action."},
    ],
)
def test_submit_turn_invalid_payload(payload):
    svc = _make_turn_service()
    app.dependency_overrides[get_character_driven_scene_turn_service] = lambda: svc

    resp = TestClient(app).post(_TURN_URL, json=payload)

    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"
    svc.submit_turn.assert_not_awaited()


@pytest.mark.parametrize(
    "exc,status,code",
    [
        (NotFoundError("Scene '1' not found"), 404, "not_found"),
        (SceneFinishedError(), 409, "scene_finished"),
        (InvalidModelError(), 422, "validation_error"),
        (CharacterNotInSceneError(), 422, "validation_error"),
        (LLMError("boom"), 502, "llm_error"),
    ],
)
def test_submit_turn_errors(exc, status, code):
    svc = _make_turn_service(side_effect=exc)
    app.dependency_overrides[get_character_driven_scene_turn_service] = lambda: svc

    resp = TestClient(app).post(_TURN_URL, json=_PLAYER_TURN_PAYLOAD)

    assert resp.status_code == status
    assert resp.json()["error"]["code"] == code


# --- POST /character-play/scenes/{scene_id}/turns/{item_id}/replace ---

_REPLACE_URL = f"{_TURN_URL}/2/replace"


def test_replace_turn_success():
    svc = _make_turn_service()
    app.dependency_overrides[get_character_driven_scene_turn_service] = lambda: svc

    resp = TestClient(app).post(_REPLACE_URL, json=_PLAYER_TURN_PAYLOAD)

    assert resp.status_code == 200
    assert resp.json() == {
        "data": {
            "id": 2,
            "actor": {"type": "player"},
            "input": {"action": "I look for light."},
            "character_action": None,
            "narration": "A lantern flickers.",
            "llm_data": {
                "character_model_id": None,
                "narrator_model_id": "narrator-model",
            },
        }
    }
    svc.replace_turn.assert_awaited_once()
    assert svc.replace_turn.await_args.args[:3] == (_STORY_ID, 1, 2)
    svc.submit_turn.assert_not_awaited()


def test_replace_turn_invalid_payload():
    svc = _make_turn_service()
    app.dependency_overrides[get_character_driven_scene_turn_service] = lambda: svc

    resp = TestClient(app).post(
        _REPLACE_URL, json={**_PLAYER_TURN_PAYLOAD, "action": ""}
    )

    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"
    svc.replace_turn.assert_not_awaited()


@pytest.mark.parametrize(
    "exc,status,code",
    [
        (NotFoundError("Item '2' not found"), 404, "not_found"),
        (SceneFinishedError(), 409, "scene_finished"),
        (NotLastItemError(), 409, "not_last_item"),
        (ItemNotReplaceableError(), 409, "not_replaceable"),
        (InvalidModelError(), 422, "validation_error"),
        (LLMError("boom"), 502, "llm_error"),
    ],
)
def test_replace_turn_errors(exc, status, code):
    svc = _make_turn_service(side_effect=exc)
    app.dependency_overrides[get_character_driven_scene_turn_service] = lambda: svc

    resp = TestClient(app).post(_REPLACE_URL, json=_PLAYER_TURN_PAYLOAD)

    assert resp.status_code == status
    assert resp.json()["error"]["code"] == code


# --- PUT /character-play/scenes/{scene_id}/items/{item_id} ---

_ITEM_URL = f"{_URL}/1/items"


def _make_item_service(
    edit_side_effect: Exception | None = None,
    delete_side_effect: Exception | None = None,
) -> MagicMock:
    svc = MagicMock()
    message = CharacterDrivenMessage(
        id=1,
        input=None,
        narration="The edited opening.",
        llm_data=CharacterDrivenLLMData(
            character_model_id="character-model",
            narrator_model_id="narrator-model",
        ),
    )
    svc.edit_item = (
        AsyncMock(side_effect=edit_side_effect)
        if edit_side_effect is not None
        else AsyncMock(return_value=(make_scene_metadata(), message))
    )
    svc.delete_item = (
        AsyncMock(side_effect=delete_side_effect)
        if delete_side_effect is not None
        else AsyncMock(return_value=None)
    )
    return svc


def test_edit_item_success_returns_updated_item():
    svc = _make_item_service()
    app.dependency_overrides[get_character_driven_scene_item_service] = lambda: svc

    resp = TestClient(app).put(
        f"{_ITEM_URL}/1", json={"narration": "The edited opening."}
    )

    assert resp.status_code == 200
    assert resp.json() == {
        "data": {
            "id": 1,
            "actor": None,
            "input": None,
            "character_action": None,
            "narration": "The edited opening.",
            "llm_data": {
                "character_model_id": "character-model",
                "narrator_model_id": "narrator-model",
            },
        }
    }
    svc.edit_item.assert_awaited_once_with(
        _STORY_ID, 1, 1, "The edited opening."
    )


@pytest.mark.parametrize("narration", ["", "x" * 4001])
def test_edit_item_rejects_invalid_narration(narration):
    svc = _make_item_service()
    app.dependency_overrides[get_character_driven_scene_item_service] = lambda: svc

    resp = TestClient(app).put(f"{_ITEM_URL}/1", json={"narration": narration})

    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"
    svc.edit_item.assert_not_awaited()


def test_delete_item_success_returns_success():
    svc = _make_item_service()
    app.dependency_overrides[get_character_driven_scene_item_service] = lambda: svc

    resp = TestClient(app).delete(f"{_ITEM_URL}/2")

    assert resp.status_code == 200
    assert resp.json() == {"success": True}
    svc.delete_item.assert_awaited_once_with(_STORY_ID, 1, 2)


@pytest.mark.parametrize(
    "exc,status,code",
    [
        (NotFoundError("Item '9' not found"), 404, "not_found"),
        (SceneFinishedError(), 409, "scene_finished"),
        (NotLastItemError(), 409, "not_last_item"),
        (
            OpeningItemNotDeletableError(),
            409,
            "opening_item_not_deletable",
        ),
    ],
)
def test_delete_item_domain_errors(exc, status, code):
    svc = _make_item_service(delete_side_effect=exc)
    app.dependency_overrides[get_character_driven_scene_item_service] = lambda: svc

    resp = TestClient(app).delete(f"{_ITEM_URL}/2")

    assert resp.status_code == status
    assert resp.json() == {"error": {"code": code, "message": exc.message}}


# --- GET /character-play/scenes/{scene_id}/summary/draft ---

_SUMMARY_DRAFT_URL = f"{_URL}/1/summary/draft"


def _make_summary_service(
    result: list[str] | None = None, side_effect: Exception | None = None
) -> MagicMock:
    svc = MagicMock()
    svc.draft = AsyncMock(return_value=result, side_effect=side_effect)
    return svc


def test_summary_draft_success_returns_items_and_no_store_header():
    svc = _make_summary_service(["The crew uncovered a betrayal."])
    app.dependency_overrides[get_character_driven_scene_summary_service] = lambda: svc

    resp = TestClient(app).get(_SUMMARY_DRAFT_URL)

    assert resp.status_code == 200
    assert resp.json() == {"data": {"summary": ["The crew uncovered a betrayal."]}}
    assert resp.headers["cache-control"] == "no-store"
    svc.draft.assert_awaited_once_with(_STORY_ID, 1)


@pytest.mark.parametrize(
    "exc,status,code",
    [
        (NotFoundError("Scene '1' not found"), 404, "not_found"),
        (SceneFinishedError(), 409, "scene_finished"),
        (LLMError("boom"), 502, "llm_error"),
    ],
)
def test_summary_draft_errors(exc, status, code):
    svc = _make_summary_service(side_effect=exc)
    app.dependency_overrides[get_character_driven_scene_summary_service] = lambda: svc

    resp = TestClient(app).get(_SUMMARY_DRAFT_URL)

    assert resp.status_code == status
    assert resp.json()["error"]["code"] == code


# --- GET /character-play/scenes/{scene_id}/characters/{character_id}/memory/draft ---

_MEMORY_DRAFT_URL = f"{_URL}/1/characters/navigator/memory/draft"


def _make_memory_service(
    result: list[str] | None = None, side_effect: Exception | None = None
) -> MagicMock:
    svc = MagicMock()
    svc.draft = AsyncMock(return_value=result, side_effect=side_effect)
    return svc


def test_memory_draft_success_returns_items_and_no_store_header():
    svc = _make_memory_service(["The captain trusted the navigator's warning."])
    app.dependency_overrides[get_character_driven_scene_memory_service] = lambda: svc

    resp = TestClient(app).get(_MEMORY_DRAFT_URL)

    assert resp.status_code == 200
    assert resp.json() == {
        "data": {
            "character_id": "navigator",
            "memory_updates": ["The captain trusted the navigator's warning."],
        }
    }
    assert resp.headers["cache-control"] == "no-store"
    svc.draft.assert_awaited_once_with(_STORY_ID, 1, "navigator")


def test_memory_draft_empty_updates_is_valid():
    svc = _make_memory_service([])
    app.dependency_overrides[get_character_driven_scene_memory_service] = lambda: svc

    resp = TestClient(app).get(_MEMORY_DRAFT_URL)

    assert resp.status_code == 200
    assert resp.json() == {"data": {"character_id": "navigator", "memory_updates": []}}


def test_world_memory_draft_returns_empty_updates():
    svc = _make_memory_service([])
    app.dependency_overrides[get_character_driven_scene_memory_service] = lambda: svc

    resp = TestClient(app).get(f"{_URL}/1/characters/world/memory/draft")

    assert resp.status_code == 200
    assert resp.json() == {"data": {"character_id": "world", "memory_updates": []}}
    assert resp.headers["cache-control"] == "no-store"
    svc.draft.assert_awaited_once_with(_STORY_ID, 1, "world")


@pytest.mark.parametrize(
    "exc,status,code",
    [
        (NotFoundError("Character 'navigator' not found"), 404, "not_found"),
        (SceneFinishedError(), 409, "scene_finished"),
        (CharacterNotParticipantError(), 409, "character_not_in_scene"),
        (LLMError("boom"), 502, "llm_error"),
    ],
)
def test_memory_draft_errors(exc, status, code):
    svc = _make_memory_service(side_effect=exc)
    app.dependency_overrides[get_character_driven_scene_memory_service] = lambda: svc

    resp = TestClient(app).get(_MEMORY_DRAFT_URL)

    assert resp.status_code == status
    assert resp.json()["error"]["code"] == code


# --- POST /character-play/scenes/{scene_id}/finish ---


def test_finish_scene_success_returns_saved_payload():
    metadata = make_scene_metadata(
        story_id=_STORY_ID,
        scene_id=1,
        character_ids=["navigator"],
        user_character_id="hero",
    ).model_copy(update={"finished": True, "scene_summary": _FINISH_PAYLOAD["scene_summary"]})
    svc = MagicMock()
    svc.finish = AsyncMock(return_value=metadata)
    app.dependency_overrides[get_character_driven_scene_finish_service] = lambda: svc

    resp = TestClient(app).post(_FINISH_URL, json=_FINISH_PAYLOAD)

    assert resp.status_code == 200
    assert resp.json() == {
        "data": {
            "id": 1,
            "finished": True,
            "scene_summary": ["The crew uncovered a betrayal."],
            "character_memory_updates": {
                "navigator": ["The harbor master cannot be trusted."],
                "hero": [],
            },
        }
    }
    svc.finish.assert_awaited_once_with(
        _STORY_ID,
        1,
        _FINISH_PAYLOAD["scene_summary"],
        _FINISH_PAYLOAD["character_memory_updates"],
    )


@pytest.mark.parametrize(
    "exc,status,code",
    [
        (NotFoundError("Scene '1' not found"), 404, "not_found"),
        (SceneFinishedError(), 409, "scene_finished"),
        (InvalidCharacterMemoryUpdatesError(), 422, "validation_error"),
    ],
)
def test_finish_scene_domain_errors(exc, status, code):
    svc = MagicMock()
    svc.finish = AsyncMock(side_effect=exc)
    app.dependency_overrides[get_character_driven_scene_finish_service] = lambda: svc

    resp = TestClient(app).post(_FINISH_URL, json=_FINISH_PAYLOAD)

    assert resp.status_code == status
    assert resp.json()["error"]["code"] == code


@pytest.mark.parametrize(
    "override",
    [
        {"scene_summary": []},
        {"scene_summary": [""]},
        {"scene_summary": ["summary"] * 101},
        {
            "character_memory_updates": {
                "navigator": [""],
                "hero": [],
            }
        },
    ],
)
def test_finish_scene_invalid_payload(override):
    svc = MagicMock()
    svc.finish = AsyncMock()
    app.dependency_overrides[get_character_driven_scene_finish_service] = lambda: svc

    resp = TestClient(app).post(_FINISH_URL, json={**_FINISH_PAYLOAD, **override})

    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"
    svc.finish.assert_not_awaited()
