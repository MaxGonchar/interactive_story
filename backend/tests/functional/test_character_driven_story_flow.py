from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.api.dependencies import (
    get_memory_agent_client,
    get_narrator_client_factory,
    get_world_agent_client_factory,
)
from app.exceptions import LLMError
from app.llm.memory_agent_client import MemoryAgentClient
from app.llm.world_agent_client import WorldAgentClient
from app.main import app
from tests.functional.conftest import _CHARACTER_STORY_ID

_STORY_URL = f"/api/stories/{_CHARACTER_STORY_ID}"
_SCENES_URL = f"{_STORY_URL}/character-play/scenes"
_SCENE_URL = f"{_SCENES_URL}/1"
_PLAYER_TURN_URL = f"{_SCENE_URL}/turns"
_CHARACTER_TURN_URL = f"{_SCENE_URL}/turns"
_SUMMARY_DRAFT_URL = f"{_SCENE_URL}/summary/draft"
_CAPTAIN_MEMORY_DRAFT_URL = (
    f"{_SCENE_URL}/characters/captain/memory/draft"
)
_NAVIGATOR_MEMORY_DRAFT_URL = (
    f"{_SCENE_URL}/characters/navigator/memory/draft"
)

_CREATE_PAYLOAD = {
    "user_character_id": "captain",
    "character_ids": ["navigator"],
    "context": ["The ship has reached the harbor."],
    "general_scene_guide": "Keep the tension rising.",
    "writing_style": "Cinematic and concise.",
    "first_message": "A bell rings through the fog.",
    "character_model_id": "character-model",
    "narrator_model_id": "narrator-model",
}

_PLAYER_TURN_PAYLOAD = {
    "actor": {"type": "player"},
    "action": "I search the pier for a lantern.",
    "character_model_id": "character-model",
    "narrator_model_id": "narrator-model",
}

_CHARACTER_TURN_PAYLOAD = {
    "actor": {"type": "character", "character_id": "navigator"},
    "guidance": "Point out the safest route.",
    "character_model_id": "character-model",
    "narrator_model_id": "narrator-model",
}

_FINISH_PAYLOAD = {
    "scene_summary": ["The crew found a safe passage."],
    "character_memory_updates": {
        "captain": ["The crew found a safe passage."],
        "navigator": ["The crew found a safe passage."],
    },
}


# --- Character-driven story lifecycle ---


def test_character_driven_story_lifecycle(character_driven_client):
    client, character_agent_client = character_driven_client

    create_response = client.post(_SCENES_URL, json=_CREATE_PAYLOAD)

    assert create_response.status_code == 201
    assert create_response.json() == {"data": {"id": 1, "finished": False}}

    scene_response = client.get(_SCENE_URL)

    assert scene_response.status_code == 200
    assert scene_response.json() == {
        "data": {
            "id": 1,
            "finished": False,
            "user_character_id": "captain",
            "character_ids": ["navigator"],
            "scene_description": {
                "general_scene_guide": "Keep the tension rising.",
                "writing_style": "Cinematic and concise.",
            },
            "context": ["The ship has reached the harbor."],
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
                }
            ],
        }
    }

    player_response = client.post(_PLAYER_TURN_URL, json=_PLAYER_TURN_PAYLOAD)

    assert player_response.status_code == 200
    assert player_response.json() == {
        "data": {
            "id": 2,
            "actor": {"type": "player"},
            "input": {"action": "I search the pier for a lantern."},
            "character_action": None,
            "narration": "The lantern swings over the pier.",
            "llm_data": {
                "character_model_id": None,
                "narrator_model_id": "narrator-model",
            },
        }
    }

    character_response = client.post(
        _CHARACTER_TURN_URL, json=_CHARACTER_TURN_PAYLOAD
    )

    assert character_response.status_code == 200
    assert character_response.json() == {
        "data": {
            "id": 3,
            "actor": {"type": "character", "character_id": "navigator"},
            "input": {"guidance": "Point out the safest route."},
            "character_action": (
                "**INTERNAL:** The navigator sees a safe route.\n"
                "**ACTION:** The navigator points toward the harbor.\n"
                "**SPEECH:** This way.\n"
                "**TONE:** Alert"
            ),
            "narration": "The navigator points toward the harbor.",
            "llm_data": {
                "character_model_id": "character-model",
                "narrator_model_id": "narrator-model",
            },
        }
    }

    replace_response = client.post(
        f"{_CHARACTER_TURN_URL}/3/replace",
        json={
            **_CHARACTER_TURN_PAYLOAD,
            "guidance": "Warn the captain about the harbor master.",
        },
    )

    assert replace_response.status_code == 200
    assert replace_response.json() == {
        "data": {
            "id": 3,
            "actor": {"type": "character", "character_id": "navigator"},
            "input": {"guidance": "Warn the captain about the harbor master."},
            "character_action": (
                "**INTERNAL:** The navigator sees a safe route.\n"
                "**ACTION:** The navigator points toward the harbor.\n"
                "**SPEECH:** This way.\n"
                "**TONE:** Alert"
            ),
            "narration": "The navigator warns the captain.",
            "llm_data": {
                "character_model_id": "character-model",
                "narrator_model_id": "narrator-model",
            },
        }
    }

    edit_response = client.put(
        f"{_SCENE_URL}/items/3",
        json={"narration": "The navigator signals the captain to stay back."},
    )

    assert edit_response.status_code == 200
    assert edit_response.json() == {
        "data": {
            "id": 3,
            "actor": {"type": "character", "character_id": "navigator"},
            "input": {"guidance": "Warn the captain about the harbor master."},
            "character_action": (
                "**INTERNAL:** The navigator sees a safe route.\n"
                "**ACTION:** The navigator points toward the harbor.\n"
                "**SPEECH:** This way.\n"
                "**TONE:** Alert"
            ),
            "narration": "The navigator signals the captain to stay back.",
            "llm_data": {
                "character_model_id": "character-model",
                "narrator_model_id": "narrator-model",
            },
        }
    }

    delete_response = client.delete(f"{_SCENE_URL}/items/3")

    assert delete_response.status_code == 200
    assert delete_response.json() == {"success": True}

    scene_after_delete = client.get(_SCENE_URL)

    assert scene_after_delete.status_code == 200
    assert scene_after_delete.json()["data"]["items"] == [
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
            "input": {"action": "I search the pier for a lantern."},
            "character_action": None,
            "narration": "The lantern swings over the pier.",
            "llm_data": {
                "character_model_id": None,
                "narrator_model_id": "narrator-model",
            },
        },
    ]

    summary_draft = client.get(_SUMMARY_DRAFT_URL)
    captain_memory_draft = client.get(_CAPTAIN_MEMORY_DRAFT_URL)
    navigator_memory_draft = client.get(_NAVIGATOR_MEMORY_DRAFT_URL)

    assert summary_draft.status_code == 200
    assert summary_draft.json() == {
        "data": {"summary": ["The crew found a safe passage."]}
    }
    assert captain_memory_draft.status_code == 200
    assert captain_memory_draft.json() == {
        "data": {
            "character_id": "captain",
            "memory_updates": ["The crew found a safe passage."],
        }
    }
    assert navigator_memory_draft.status_code == 200
    assert navigator_memory_draft.json() == {
        "data": {
            "character_id": "navigator",
            "memory_updates": ["The crew found a safe passage."],
        }
    }

    finish_response = client.post(
        f"{_SCENE_URL}/finish", json=_FINISH_PAYLOAD
    )

    assert finish_response.status_code == 200
    assert finish_response.json() == {
        "data": {
            "id": 1,
            "finished": True,
            "scene_summary": ["The crew found a safe passage."],
            "character_memory_updates": {
                "captain": ["The crew found a safe passage."],
                "navigator": ["The crew found a safe passage."],
            },
        }
    }

    finished_scene = client.get(_SCENE_URL)
    finished_story = client.get(_STORY_URL)

    assert finished_scene.status_code == 200
    assert finished_scene.json()["data"]["finished"] is True
    assert finished_scene.json()["data"]["scene_summary"] == [
        "The crew found a safe passage."
    ]
    assert finished_story.status_code == 200
    assert finished_story.json() == {
        "data": {
            "id": _CHARACTER_STORY_ID,
            "title": "Character Flow Test",
            "type": "character_driven",
            "scenes": [{"id": 1, "finished": True}],
            "active_scene_id": None,
        }
    }

    finished_turn = client.post(_PLAYER_TURN_URL, json=_PLAYER_TURN_PAYLOAD)
    finished_draft = client.get(_SUMMARY_DRAFT_URL)

    assert finished_turn.status_code == 409
    assert finished_turn.json()["error"]["code"] == "scene_finished"
    assert finished_draft.status_code == 409
    assert finished_draft.json()["error"]["code"] == "scene_finished"

    next_scene_response = client.post(
        _SCENES_URL,
        json={**_CREATE_PAYLOAD, "first_message": "The crew returns to the harbor."},
    )

    assert next_scene_response.status_code == 201
    assert next_scene_response.json() == {"data": {"id": 2, "finished": False}}

    next_character_response = client.post(
        f"{_SCENES_URL}/2/turns",
        json=_CHARACTER_TURN_PAYLOAD,
    )

    assert next_character_response.status_code == 200
    assert next_character_response.json()["data"]["id"] == 2
    assert character_agent_client.invoke.await_args.kwargs["character"].memory == [
        "The crew found a safe passage."
    ]


def test_failed_character_turn_does_not_append_an_item(character_driven_client):
    client, character_agent_client = character_driven_client
    character_agent_client.invoke.side_effect = LLMError("Character generation failed")

    create_response = client.post(_SCENES_URL, json=_CREATE_PAYLOAD)
    failed_turn = client.post(
        f"{_SCENES_URL}/1/turns",
        json=_CHARACTER_TURN_PAYLOAD,
    )
    scene_response = client.get(f"{_SCENES_URL}/1")

    assert create_response.status_code == 201
    assert failed_turn.status_code == 502
    assert failed_turn.json()["error"]["code"] == "llm_error"
    assert scene_response.status_code == 200
    assert scene_response.json()["data"]["items"] == [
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
        }
    ]


def test_world_is_not_allowed_as_player(character_driven_client):
    client, _ = character_driven_client

    response = client.post(_SCENES_URL, json={**_CREATE_PAYLOAD, "user_character_id": "world"})

    assert response.status_code == 422
    assert response.json() == {
        "error": {"code": "validation_error", "message": "World cannot be the player character"}
    }


def test_untriggered_world_draft_review_finish_and_later_scene(character_driven_client):
    client, _ = character_driven_client
    world_agent = app.dependency_overrides[get_world_agent_client_factory]()("unused")
    responses = iter(['{"items":[]}', '{"items":["A ferry arrived."]}'])
    captured = []

    async def invoke(messages):
        captured.append(messages)
        return SimpleNamespace(
            content=next(responses),
            response_metadata={
                "provider_model_id": "provider-memory",
                "provider_created": 1700000000,
                "duration_ms": 100,
            },
            usage_metadata={"input_tokens": 1, "output_tokens": 1, "total_tokens": 2},
        )

    app.dependency_overrides[get_memory_agent_client] = lambda: MemoryAgentClient(
        model=SimpleNamespace(ainvoke=invoke)
    )
    create_payload = {
        **_CREATE_PAYLOAD,
        "character_ids": ["world"],
        "context": ["PRIVATE_CONTEXT_SENTINEL"],
        "first_message": "NARRATION_SENTINEL",
    }

    created = client.post(_SCENES_URL, json=create_payload)
    player_turn = client.post(
        _PLAYER_TURN_URL, json={**_PLAYER_TURN_PAYLOAD, "action": "PRIVATE_ACTION_SENTINEL"}
    )
    draft_url = f"{_SCENE_URL}/characters/world/memory/draft"
    empty_draft = client.get(draft_url)
    draft = client.get(draft_url)
    missing = client.post(
        f"{_SCENE_URL}/finish",
        json={"scene_summary": ["Summary"], "character_memory_updates": {"captain": []}},
    )
    extra = client.post(
        f"{_SCENE_URL}/finish",
        json={
            "scene_summary": ["Summary"],
            "character_memory_updates": {"captain": [], "world": [], "stranger": []},
        },
    )
    updates = {
        "captain": [],
        "world": ["The ferry was delayed.", "A ferry arrived.", "A ferry arrived."],
    }
    finished = client.post(
        f"{_SCENE_URL}/finish",
        json={"scene_summary": ["Summary"], "character_memory_updates": updates},
    )
    later_scene = client.post(_SCENES_URL, json=create_payload)
    later_turn = client.post(
        f"{_SCENES_URL}/2/turns",
        json={**_CHARACTER_TURN_PAYLOAD, "actor": {"type": "character", "character_id": "world"}},
    )

    assert created.status_code == 201
    assert player_turn.status_code == 200
    assert empty_draft.json() == {"data": {"character_id": "world", "memory_updates": []}}
    assert draft.json() == {
        "data": {"character_id": "world", "memory_updates": ["A ferry arrived."]}
    }
    assert empty_draft.status_code == draft.status_code == 200
    for messages in captured:
        prompt = "".join(message.content for message in messages)
        assert "A foggy harbor." in prompt
        assert "The ferry was delayed." in prompt
        assert "A ferry arrived." not in prompt
        assert "NARRATION_SENTINEL" in prompt
        assert "The lantern swings over the pier." in prompt
        assert "PRIVATE_CONTEXT_SENTINEL" not in prompt
        assert "PRIVATE_ACTION_SENTINEL" not in prompt
    assert missing.status_code == extra.status_code == 422
    assert finished.status_code == 200
    assert finished.json() == {"data": {
        "id": 1, "finished": True, "scene_summary": ["Summary"],
        "character_memory_updates": updates,
    }}
    assert later_scene.status_code == 201
    assert later_turn.status_code == 200
    assert world_agent.invoke.await_args.kwargs["world_history"] == [
        "The ferry was delayed.", "A ferry arrived."
    ]


def test_finish_accepts_empty_world_updates(character_driven_client):
    client, _ = character_driven_client
    world_agent = app.dependency_overrides[get_world_agent_client_factory]()("unused")
    create_payload = {**_CREATE_PAYLOAD, "character_ids": ["world"]}
    updates = {"captain": [], "world": []}

    created = client.post(_SCENES_URL, json=create_payload)
    finished = client.post(
        f"{_SCENE_URL}/finish",
        json={"scene_summary": ["Summary"], "character_memory_updates": updates},
    )
    later_scene = client.post(_SCENES_URL, json=create_payload)
    later_turn = client.post(
        f"{_SCENES_URL}/2/turns",
        json={**_CHARACTER_TURN_PAYLOAD, "actor": {"type": "character", "character_id": "world"}},
    )

    assert created.status_code == 201
    assert finished.status_code == 200
    assert finished.json() == {"data": {
        "id": 1, "finished": True, "scene_summary": ["Summary"],
        "character_memory_updates": updates,
    }}
    assert later_scene.status_code == 201
    assert later_turn.status_code == 200
    assert world_agent.invoke.await_args.kwargs["world_history"] == ["The ferry was delayed."]


def test_world_turn_replace_edit_and_delete(character_driven_client):
    client, _ = character_driven_client
    world_agent = app.dependency_overrides[get_world_agent_client_factory]()("unused")
    world_request = {
        **_CHARACTER_TURN_PAYLOAD,
        "actor": {"type": "character", "character_id": "world"},
    }

    created = client.post(_SCENES_URL, json={**_CREATE_PAYLOAD, "character_ids": ["world"]})
    turn = client.post(_CHARACTER_TURN_URL, json=world_request)
    replacement = client.post(
        f"{_CHARACTER_TURN_URL}/2/replace",
        json={**world_request, "guidance": None},
    )
    edited = client.put(f"{_SCENE_URL}/items/2", json={"narration": "A ship arrives."})
    deleted = client.delete(f"{_SCENE_URL}/items/2")
    scene = client.get(_SCENE_URL)

    assert created.status_code == 201
    assert turn.status_code == 200
    assert turn.json()["data"] == {
        "id": 2,
        "actor": {"type": "character", "character_id": "world"},
        "input": {"guidance": "Point out the safest route."},
        "character_action": "**ACTION:** A bell rings in the fog.",
        "narration": "The lantern swings over the pier.",
        "llm_data": {"character_model_id": "character-model", "narrator_model_id": "narrator-model"},
    }
    assert replacement.status_code == 200
    assert replacement.json()["data"]["id"] == 2
    assert world_agent.invoke.await_args.kwargs == {
        "world_description": "A foggy harbor.",
        "world_history": ["The ferry was delayed."],
        "scene_narrations": ["A bell rings through the fog."],
        "player_guidance": None,
    }
    assert edited.status_code == 200
    assert edited.json()["data"]["narration"] == "A ship arrives."
    assert deleted.status_code == 200
    assert [item["id"] for item in scene.json()["data"]["items"]] == [1]


@pytest.mark.parametrize("failure", ["private", "narrator"])
def test_failed_world_turn_and_replacement_leave_scene_unchanged(character_driven_client, failure):
    client, _ = character_driven_client
    world_agent = app.dependency_overrides[get_world_agent_client_factory]()("unused")
    narrator = app.dependency_overrides[get_narrator_client_factory]()("unused")
    world_request = {
        **_CHARACTER_TURN_PAYLOAD,
        "actor": {"type": "character", "character_id": "world"},
    }
    client.post(_SCENES_URL, json={**_CREATE_PAYLOAD, "character_ids": ["world"]})
    original = client.post(_CHARACTER_TURN_URL, json=world_request).json()["data"]
    if failure == "private":
        world_agent.invoke.return_value.result = {"action": "Fog.", "internal": "private"}
    else:
        narrator.invoke.side_effect = LLMError("Narrator failed")

    failed_append = client.post(_CHARACTER_TURN_URL, json=world_request)
    failed_replace = client.post(f"{_CHARACTER_TURN_URL}/2/replace", json=world_request)
    scene = client.get(_SCENE_URL)

    assert failed_append.status_code == 502
    assert failed_replace.status_code == 502
    assert failed_append.json() == failed_replace.json() == {
        "error": {"code": "llm_error", "message": "LLM request failed"}
    }
    assert scene.json()["data"]["items"][1:] == [original]


@pytest.mark.parametrize("output", ['{"action":"Fog."', '{"action":"Fog.","internal":"private"}'])
def test_invalid_world_model_output_returns_502_without_changes(character_driven_client, output):
    client, _ = character_driven_client
    world_request = {
        **_CHARACTER_TURN_PAYLOAD,
        "actor": {"type": "character", "character_id": "world"},
    }
    client.post(_SCENES_URL, json={**_CREATE_PAYLOAD, "character_ids": ["world"]})
    original = client.post(_CHARACTER_TURN_URL, json=world_request).json()["data"]
    model = MagicMock()
    model.ainvoke = AsyncMock(return_value=MagicMock(content=output))
    app.dependency_overrides[get_world_agent_client_factory] = (
        lambda: lambda _: WorldAgentClient(model)
    )

    failed_append = client.post(_CHARACTER_TURN_URL, json=world_request)
    failed_replace = client.post(f"{_CHARACTER_TURN_URL}/2/replace", json=world_request)
    scene = client.get(_SCENE_URL)

    assert failed_append.status_code == failed_replace.status_code == 502
    assert failed_append.json() == failed_replace.json() == {
        "error": {"code": "llm_error", "message": "LLM request failed"}
    }
    assert scene.json()["data"]["items"][1:] == [original]
