# API Contract

## Overview

- API base path: `/api`
- Request and response bodies use JSON unless noted otherwise.
- Error responses use the common shape described below.

## Errors

```json
{
    "error": {
        "code": "string",
        "message": "string"
    }
}
```

Request validation errors return `422` with code `validation_error`. Domain errors return their configured status and error code. Unhandled errors return `500` with code `internal_error`; LLM provider failures return `502` with code `llm_error`. Framework HTTP errors use code `http_error`.

Common domain errors include:

| Status | Code | Meaning |
|---|---|---|
| 404 | `not_found` | Requested story, scene, character, or message was not found. |
| 409 | `scene_finished` | The operation is not allowed on a finished scene. |
| 409 | `not_last_item` | Only the last character-driven scene item can be deleted. |
| 409 | `opening_item_not_deletable` | The opening character-driven scene item cannot be deleted. |
| 409 | `active_scene_exists` | A new scene cannot be created while one is unfinished. |
| 409 | `not_replaceable` | The requested character-driven item has no turn input to replace. |
| 409 | `character_not_in_scene` | A memory draft was requested for a character that is not a scene participant. |
| 409 | `narrator_mode_not_supported` | Narrator mode is only supported for `scene` stories. |
| 409 | `no_steps` | A choice operation requires at least one existing step. |
| 409 | `no_assistant_message` | There is no last assistant message to regenerate. |
| 409 | `no_user_message` | There is no preceding user message to regenerate from. |
| 422 | `validation_error` | The request is invalid or references an unavailable model. |
| 502 | `llm_error` | An upstream language-model request failed. |
| 500 | `internal_error` | An unexpected server or configuration error occurred. |

## Health

### GET /health

Health check. This route is outside the `/api` prefix.

**Response 200**

```json
{"status": "ok"}
```

## Stories and Reference Data

### GET /api/stories

List stories, ordered by `created_at` descending.

**Response 200**

```json
{
    "data": [
        {
            "id": "8fa93a9e-8dad-4fcb-b9cf-8e39f1707ec8",
            "title": "The Black Harbor",
            "type": "scene"
        }
    ]
}
```

`type` is `scene`, `choice_driven`, or `character_driven`.

### GET /api/stories/{story_id}

Return story metadata and its ordered scene references. The scenes are ordered by numeric scene ID. `active_scene_id` is `null` when no scene is unfinished.

**Response 200**

```json
{
    "data": {
        "id": "8fa93a9e-8dad-4fcb-b9cf-8e39f1707ec8",
        "title": "The Black Harbor",
        "type": "scene",
        "scenes": [
            {"id": 1, "finished": true},
            {"id": 2, "finished": false}
        ],
        "active_scene_id": 2
    }
}
```

**Response 404**: story not found.

### GET /api/stories/{story_id}/characters

List the characters available in a story.

**Response 200**

```json
{
    "data": [
        {"id": "captain", "name": "The Captain", "type": "character"},
        {"id": "world", "name": "The World", "type": "world"}
    ]
}
```

Every character-list item has a `type` discriminator: `character` or `world`. Cards must explicitly declare one of these values; World cards also require a non-blank `features.description`. The list operation validates the story's cards and rejects more than one World card. Missing or invalid types, invalid World descriptions, and duplicate World cards are reported as `500 internal_error` configuration failures.

### GET /api/models

Return configured language models and the default model ID.

**Response 200**

```json
{
    "data": {
        "models": {
            "story-model": {
                "name": "Story Model",
                "providerModelID": "provider/model-name"
            }
        },
        "default_model_id": "story-model"
    }
}
```

## Scene Endpoints

### POST /api/stories/{story_id}/scenes

Create the next scene. Creation is rejected if the story already has an unfinished scene.

**Request**

```json
{
    "user_character_id": "captain",
    "character_ids": ["navigator"],
    "context": ["The ship has reached the harbor."],
    "general_scene_guide": "Keep tension rising.",
    "writing_style": "Cinematic and concise.",
    "first_message": "A bell rings through the fog.",
    "model_id": "story-model"
}
```

`user_character_id` is required but may be `null`. `character_ids` may be omitted and defaults to an empty list. `context` must contain at least one item. A non-null user character cannot also appear in `character_ids`. Every referenced character and the model ID must exist. Narrator mode (`user_character_id: null`) is only supported for `scene` stories.

**Response 201**

```json
{"data": {"id": 3, "finished": false}}
```

**Responses**: `404` for a missing story or character; `409` for an existing active scene or unsupported narrator mode; `422` for invalid request data or unavailable model.

### GET /api/stories/{story_id}/scenes/{scene_id}

Return scene metadata and the full message history. Messages are ordered by ID. `context` and `scene_summary` are nullable; `llm_data` is omitted for messages without model metadata.

**Response 200**

```json
{
    "data": {
        "id": 3,
        "finished": false,
        "scene_description": {
            "general_scene_guide": "Keep tension rising.",
            "writing_style": "Cinematic and concise."
        },
        "scene_summary": null,
        "context": ["The ship has reached the harbor."],
        "messages": [
            {
                "id": 1,
                "role": "assistant",
                "content": "A bell rings through the fog.",
                "llm_data": {"model_id": "story-model"}
            }
        ]
    }
}
```

**Response 404**: story or scene not found.

### POST /api/stories/{story_id}/scenes/{scene_id}/play

Send a user message and receive the assistant response. The selected `model_id` is optional; when omitted, the backend uses the previous assistant message's model when available, otherwise the configured default.

**Request**

```json
{
    "content": "I look for the nearest light source.",
    "model_id": "story-model"
}
```

`content` must contain 1–4000 characters.

**Response 200**

```json
{
    "data": {
        "user_message": {
            "id": 2,
            "role": "user",
            "content": "I look for the nearest light source."
        },
        "assistant_message": {
            "id": 3,
            "role": "assistant",
            "content": "A lantern swings near a wooden post...",
            "llm_data": {"model_id": "story-model"}
        }
    }
}
```

After a successful LLM response, both messages are persisted in one atomic messages-file write. If the LLM call fails, neither message is persisted. LLM usage is recorded separately.

**Responses**: `404` for a missing story or scene; `409` if the scene is finished; `422` for invalid content or unavailable model; `502` if the LLM request fails.

### POST /api/stories/{story_id}/scenes/{scene_id}/regenerate

Regenerate the latest assistant message using the preceding user message. This replaces the existing assistant message rather than adding another message. The request has no body.

**Response 200**

```json
{
    "data": {
        "assistant_message": {
            "id": 3,
            "role": "assistant",
            "content": "A lantern swings near a wooden post...",
            "llm_data": {"model_id": "story-model"}
        }
    }
}
```

**Responses**: `404` for a missing story or scene; `409` if the scene is finished, there is no assistant message to replace, or there is no preceding user message; `502` if the LLM request fails.

### GET /api/stories/{story_id}/scenes/{scene_id}/summarize

Generate and return a scene summary. This endpoint does not finish the scene or save the summary to scene metadata; use the finish endpoint to record a summary.

**Response 200**

```json
{"data": {"summary": ["The hero discovered the map.", "He escaped the harbor."]}}
```

**Responses**: `404` for a missing story or scene; `409` if the scene is finished; `502` if the LLM request fails.

### PUT /api/stories/{story_id}/scenes/{scene_id}/messages/{message_id}

Update a message's content. The role and ID are unchanged.

**Request**

```json
{"content": "I carefully inspect the lantern."}
```

`content` must contain 1–4000 characters.

**Response 200**

```json
{"data": {"id": 2, "role": "user", "content": "I carefully inspect the lantern."}}
```

**Responses**: `404` for a missing story, scene, or message; `409` if the scene is finished; `422` for invalid content.

### DELETE /api/stories/{story_id}/scenes/{scene_id}/messages/{message_id}

Delete a message. Remaining message IDs are not renumbered.

**Response 200**

```json
{"success": true}
```

**Responses**: `404` for a missing story, scene, or message; `409` if the scene is finished.

### POST /api/stories/{story_id}/scenes/{scene_id}/finish

Finish a scene and persist its summary.

**Request**

```json
{
    "scene_summary": ["The hero discovered the map.", "He escaped the harbor."]
}
```

`scene_summary` must contain 1–100 non-empty strings.

**Response 200**

```json
{
    "data": {
        "id": 3,
        "finished": true,
        "scene_summary": ["The hero discovered the map.", "He escaped the harbor."]
    }
}
```

**Responses**: `404` for a missing story or scene; `409` if the scene is already finished; `422` for an invalid summary.

## Character-Driven Story Endpoints

### POST /api/stories/{story_id}/character-play/scenes

Create the next character-driven scene. Creation is rejected while the story has an unfinished scene.

**Request**

```json
{
    "user_character_id": "captain",
    "character_ids": ["navigator"],
    "context": ["The ship has reached the harbor."],
    "general_scene_guide": "Keep the tension rising.",
    "writing_style": "Cinematic and concise.",
    "first_message": "A bell rings through the fog.",
    "character_model_id": "character-model",
    "narrator_model_id": "narrator-model"
}
```

`user_character_id` is required and may be `null`; it cannot refer to a World card. `character_ids` defaults to an empty list and must not contain duplicates or the player character. World may be included as a supporting participant. Every referenced character and both model IDs must exist, and referenced character cards must have valid configuration. `context` must contain at least one non-empty string; the guide, style, and opening narration must be non-empty. The opening narration is limited to 4000 characters. The opening item stores both model IDs selected at creation.

**Response 201**

```json
{"data": {"id": 1, "finished": false}}
```

**Errors**: `404 not_found` for a missing story or character; `409 active_scene_exists` if another scene is unfinished; `422 validation_error` for invalid fields, World as player, or unavailable models; `500 internal_error` for invalid character-card configuration.

### GET /api/stories/{story_id}/character-play/scenes/{scene_id}

Return the scene setup, lifecycle state, summary, and ordered story items.

**Response 200**

```json
{
    "data": {
        "id": 1,
        "finished": false,
        "user_character_id": "captain",
        "character_ids": ["navigator"],
        "scene_description": {
            "general_scene_guide": "Keep the tension rising.",
            "writing_style": "Cinematic and concise."
        },
        "context": ["The ship has reached the harbor."],
        "scene_summary": null,
        "items": [
            {
                "id": 1,
                "actor": null,
                "input": null,
                "character_action": null,
                "narration": "A bell rings through the fog.",
                "llm_data": {
                    "character_model_id": "character-model",
                    "narrator_model_id": "narrator-model"
                }
            }
        ]
    }
}
```

The opening item has null `actor`, `input`, and `character_action`. Player items use `actor: {"type": "player"}`, `input.action`, and a null `character_model_id`. Character items use `actor: {"type": "character", "character_id": "..."}`, optional `input.guidance`, and the generated `character_action`. Every item contains its narration and the model IDs used. **Errors**: `404 not_found` if the story or scene does not exist.

### POST /api/stories/{story_id}/character-play/scenes/{scene_id}/turns

Submit a player or character turn. A player turn invokes the narrator. A character turn invokes the selected character agent and then the narrator. The server persists one item only after all required model calls succeed.

**Player request**

```json
{
    "actor": {"type": "player"},
    "action": "I look for the nearest light source.",
    "character_model_id": "character-model",
    "narrator_model_id": "narrator-model"
}
```

**Character request**

```json
{
    "actor": {"type": "character", "character_id": "navigator"},
    "guidance": "Warn the captain about the harbor master.",
    "character_model_id": "character-model",
    "narrator_model_id": "narrator-model"
}
```

For a player actor, `action` is required and `guidance` is not accepted. Character actors do not accept `action`; their `guidance` is optional, and an omitted or empty value means no additional direction. Both model IDs are required in either request. A character must be included in the scene's `character_ids`.

When the selected participant is World, its agent receives only its description, accumulated event memory, ordered narration, and optional guidance. It returns exactly one non-blank `action`; extra fields, including `internal`, are rejected. The narrator retains the normal scene context and is instructed to attribute minor-actor actions and dialogue to those actors, not to World. World uses the same item, replacement, and usage contracts as other character turns.

World is represented in the request and response with the ordinary character actor shape, for example `{"type": "character", "character_id": "world"}`; there is no separate World actor type. The actor must identify a participating supporting character. World cannot be selected as `user_character_id`, including when submitting or replacing a turn in an existing scene.

**Response 200**

```json
{
    "data": {
        "id": 2,
        "actor": {"type": "character", "character_id": "navigator"},
        "input": {"guidance": "Warn the captain about the harbor master."},
        "character_action": "**ACTION:** The navigator raises a lantern.",
        "narration": "The navigator leans close and warns the captain.",
        "llm_data": {
            "character_model_id": "character-model",
            "narrator_model_id": "narrator-model"
        }
    }
}
```

The character agent may omit any of its `internal`, `action`, `speech`, and `tone` values or return them as `null`; empty and whitespace-only values are treated as absent, while other strings are preserved verbatim. The narrator receives only the supplied fields rendered in the established labeled format, including `internal` for context, and is instructed not to invent omitted content or reveal private thoughts. `character_action` returns the supplied structured fields using that same partial rendering. When present, `internal` is embedded in the `character_action` string; it is not exposed as a separate API field. A turn must contain non-blank `action` or `speech`; internal-only, tone-only, or empty turns fail with `502 llm_error`. Malformed structured output and wrong field types also fail with `502 llm_error`. For older stored turns whose `action` contains legacy raw text and has no structured marker, `character_action` returns that raw `action` unchanged. For player requests, `input.action` contains the submitted action and `character_action` is `null`. Turn IDs use one more than the highest existing item ID.

**Errors**: `404 not_found` if the story, scene, or character file is missing; `409 scene_finished` if the scene is finished; `422 validation_error` if the request is invalid, a character is not part of the scene, or a selected model is unavailable; `502 llm_error` if either model call fails or character output has no non-blank action or speech. A failed turn persists no item and records no model usage.

### POST /api/stories/{story_id}/character-play/scenes/{scene_id}/turns/{item_id}/replace

Replace the latest turn using the same player or character request body as turn submission. The opening item and non-latest items cannot be replaced. The replacement keeps the existing item ID and is saved only after all required model calls succeed; on failure the original item remains unchanged. Replacing a World turn invokes the World agent and narrator again using the history before that item.

**Response 200** returns the replaced item using the same shape as a scene-detail item.

**Errors**: `404 not_found` for a missing story, scene, or item; `409 scene_finished`; `409 not_last_item` if the item is not latest; `409 not_replaceable` if the item has no turn input; `422 validation_error` for invalid input, character selection, or model IDs; `502 llm_error` if a model call fails or character output has no non-blank action or speech. On failure, the original item remains unchanged.

### PUT /api/stories/{story_id}/character-play/scenes/{scene_id}/items/{item_id}

Update only an item's narration. The actor, input, generated character action, ID, and position are unchanged. The opening item can be edited. `narration` must contain 1-4000 characters.

**Request**

```json
{"narration": "The captain turns toward a wavering light."}
```

**Response 200** returns the updated full item using the same shape as a scene detail item.

**Errors**: `404 not_found` for a missing story, scene, or item; `409 scene_finished` if the scene is finished; `422 validation_error` for invalid narration.

### DELETE /api/stories/{story_id}/character-play/scenes/{scene_id}/items/{item_id}

Delete only the current last item. Item IDs are not renumbered, and the next item uses one more than the largest remaining ID. The opening item cannot be deleted.

**Response 200**

```json
{"success": true}
```

Checks run in this order: story and scene existence, scene status, item existence, and whether the item is last; the opening-item restriction is then checked. Thus a non-last opening item returns `not_last_item`, while the opening item is never deletable. Remaining IDs are not renumbered.

**Errors**: `404 not_found` for a missing story, scene, or item; `409 scene_finished` if the scene is finished; `409 not_last_item` if the requested item is not the last item; `409 opening_item_not_deletable` if the requested item is the opening item.

### GET /api/stories/{story_id}/character-play/scenes/{scene_id}/summary/draft

Generate a fresh scene-summary draft using the configured `SUMMARY_MODEL`. This request does not save the summary or finish the scene and takes no model ID.

**Response 200**

```json
{"data": {"summary": ["The crew uncovered a betrayal."]}}
```

The response has `Cache-Control: no-store`. **Errors**: `404 not_found`; `409 scene_finished`; `502 llm_error`.

### GET /api/stories/{story_id}/character-play/scenes/{scene_id}/characters/{character_id}/memory/draft

Generate a fresh memory-update draft for one participating character, including the player character when assigned and World even if it was never triggered. An ordinary character draft uses that character's experience and private thoughts under the character-memory rules. A World draft uses only its description, recorded events, and ordered scene narration; it excludes turn inputs, internal fields, scene context, and scene summaries. Draft generation does not update the character file and uses the configured `SUMMARY_MODEL`. An empty `memory_updates` list is valid.

**Response 200**

```json
{
    "data": {
        "character_id": "navigator",
        "memory_updates": ["The captain trusted the navigator's warning."]
    }
}
```

The response has `Cache-Control: no-store`. **Errors**: `404 not_found` for a missing story, scene, or character; `409 scene_finished`; `409 character_not_in_scene`; `502 llm_error`.

### POST /api/stories/{story_id}/character-play/scenes/{scene_id}/finish

Save the reviewed summary and memory updates, then mark the scene finished.

**Request**

```json
{
    "scene_summary": ["The crew uncovered a betrayal."],
    "character_memory_updates": {
        "captain": ["The navigator warned her about the harbor master."],
        "navigator": [],
        "world": []
    }
}
```

`scene_summary` must contain 1–100 non-empty strings. `character_memory_updates` must contain exactly one key for every scene participant, including the player character if assigned and World if participating; each list may be empty. New memory entries are appended to character files, skipping entries already present or repeated in the submitted list. This example includes World; omit its key when World is not a participant. The response echoes the submitted map.

**Response 200**

```json
{
    "data": {
        "id": 1,
        "finished": true,
        "scene_summary": ["The crew uncovered a betrayal."],
        "character_memory_updates": {
            "captain": ["The navigator warned her about the harbor master."],
            "navigator": [],
            "world": []
        }
    }
}
```

The scene summary and memories are saved only by this endpoint, not by draft requests. **Errors**: `404 not_found`; `409 scene_finished`; `422 validation_error` for invalid summary or memory updates that do not match scene participants.

## Choice-Driven Story Endpoints

### GET /api/stories/{story_id}/choice-play

Return a choice-driven story and its ordered steps.

**Response 200**

```json
{
    "data": {
        "id": "8fa93a9e-8dad-4fcb-b9cf-8e39f1707ec8",
        "title": "The Black Harbor",
        "steps": [
            {
                "id": 1,
                "incoming_choice": null,
                "text": "The ship enters the harbor.",
                "choices": [{"action": "Dock", "consequence": "The crew is noticed."}]
            }
        ]
    }
}
```

**Response 404**: story not found.

### POST /api/stories/{story_id}/choice-play/generate-choices

Generate choices for the latest step.

**Response 200**

```json
{"data": {"choices": [{"action": "Dock", "consequence": "The crew is noticed."}]}}
```

**Responses**: `404` if the story or required character is missing; `409` if the story has no steps; `502` if an LLM request fails.

### POST /api/stories/{story_id}/choice-play/regenerate-choices

Clear and regenerate choices for the latest step. The response shape is the same as `generate-choices`.

**Responses**: `404` if the story or required character is missing; `409` if the story has no steps; `502` if an LLM request fails.

### POST /api/stories/{story_id}/choice-play/select-choice

Select a choice and generate the next story step.

**Request**

```json
{"action": "Dock", "consequence": "The crew is noticed."}
```

**Response 200**

```json
{
    "data": {
        "id": 2,
        "incoming_choice": {"action": "Dock", "consequence": "The crew is noticed."},
        "text": "A harbor guard approaches the ship.",
        "choices": []
    }
}
```

**Responses**: `404` if the story or required character is missing; `502` if an LLM request fails.

### PATCH /api/stories/{story_id}/choice-play/steps/{step_id}

Update a step's text.

**Request**

```json
{"text": "The ship slips quietly into the harbor."}
```

`text` must contain 1–4000 characters.

**Response 200**

```json
{"data": {"id": 1, "text": "The ship slips quietly into the harbor."}}
```

**Responses**: `404` if the story or step is missing; `422` for invalid text.

### DELETE /api/stories/{story_id}/choice-play/steps/{step_id}/forward

Truncate story history to steps whose IDs are less than or equal to `step_id`.

**Response 200**

```json
{"data": {"step_id": 1}}
```

**Response 404**: story not found.

## Status Codes

| Code | Meaning |
|---|---|
| 200 | Successful read or operation. |
| 201 | Scene created. |
| 404 | Resource not found. |
| 409 | Domain rule prevents the operation. |
| 422 | Request validation failed or selected model is unavailable. |
| 500 | Unexpected server-side or configuration error. |
| 502 | Upstream LLM request failed. |
