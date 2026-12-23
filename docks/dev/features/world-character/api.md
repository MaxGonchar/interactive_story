# World Character: API

**Status**: Draft  
**Date**: 2026-12-22

## Character listing

Add `type` to each item returned by `GET /api/stories/{story_id}/characters`. Every character card must explicitly declare its type: `character` for an ordinary character or `world` for World. Existing cards are migrated manually; missing types are invalid rather than inferred.

```json
{
  "data": [
    {"id": "mara", "name": "Mara", "type": "character"},
    {"id": "world", "name": "World", "type": "world"}
  ]
}
```

This is additive: existing `id` and `name` remain unchanged. The frontend uses the type to exclude World from the player selector while retaining it in the scene participant selector.

## Scene creation

`POST /api/stories/{story_id}/character-play/scenes` retains its existing body and response. Include the World card's ID in `character_ids` to select it; it must not be used as `user_character_id`. A request using World as the player fails with `422 validation_error`. Existing uniqueness, character-existence, model, and active-scene checks still apply.

World is optional. Scene participants cannot be modified after creation.

## Turns and replacement

Use the existing `POST /api/stories/{story_id}/character-play/scenes/{scene_id}/turns` request:

```json
{
  "actor": {"type": "character", "character_id": "world"},
  "guidance": "Bring a small development.",
  "character_model_id": "character-model",
  "narrator_model_id": "narrator-model"
}
```

Guidance can be omitted or empty. The ID need not literally be `world`; it identifies the World card. The server verifies scene participation and dispatches by the card's type. The response retains the normal character-item shape, including `actor`, `input.guidance`, `character_action`, `narration`, and `llm_data`; no new actor variant is required.

`POST .../turns/{item_id}/replace` accepts the same request and retains existing replacement semantics. Edit and delete behavior is unchanged. The World agent and narrator both have to succeed before a turn is appended or replaced; a failed replacement leaves the original intact. Existing `502 llm_error` behavior applies to failed or invalid generation.

## Memory and finish

`GET /api/stories/{story_id}/character-play/scenes/{scene_id}/characters/{character_id}/memory/draft` accepts the World ID when it is a participant. It returns the existing shape:

```json
{"data": {"character_id": "world", "memory_updates": ["The delayed ferry arrived."]}}
```

The draft is unsaved, can be empty, and uses the configured summary model. It is generated from World-appropriate inputs; see [Prompts](prompts.md). The existing summary draft is separate.

`POST .../finish` retains the existing body and requires an entry for World in `character_memory_updates` when it is a participant, even when that list is empty. The existing review, duplicate-skipping, error, and persistence behavior remains in force.

## Invalid configuration

The card discriminator and single-World rule are defined in [Storage](storage.md). Missing or invalid card types and invalid or duplicate World configuration must produce an explicit, logged configuration error rather than silently selecting a type or card; use the existing `500 internal_error` response shape for invalid local story data. Normal request validation, including an attempt to select World as player, uses `422 validation_error`.
