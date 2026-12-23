# World Character: Storage

**Status**: Draft  
**Date**: 2026-12-22

## Card

Store World with the story's character cards at `DATA_ROOT/stories/<story_id>/characters/<character_id>.yaml`. The filename supplies the character ID. Every character card has a required `type` field:

```yaml
name: "Mara"
type: "character"
features:
  traits:
    - "curious"
memory: []
```

World uses the same location with a different type:

```yaml
name: "World"
type: "world"
features:
  description: |
    A fogbound harbor where bells announce arriving ferries.
memory:
  - "The evening ferry was delayed by fog."
```

`features.description` is the single plain-text World description: setting, rules, and other manually maintained facts. It is separate from the root `memory` list of accumulated event strings. The app does not edit the description. An omitted `memory` defaults to an empty list.

`type: character` identifies an ordinary character and `type: world` identifies World. A missing or invalid type is a configuration error; no default is inferred. World must have a non-blank string description. A story may have zero or one World card. Invalid World cards and multiple World cards are also configuration errors and must not silently fall back to another card. The World feature is for character-driven stories only.

Existing character cards must be migrated manually by adding the appropriate type before using the updated application. Review any existing `type` fields, including unmodelled hand-authored fields, and resolve conflicts manually. No automatic migration or fallback is planned.

## History

When finishing a scene with World as a participant, the user reviews a draft list of events and submits it in the normal per-character memory update map. Approved, non-duplicate strings are appended to `memory` by the existing character repository. An empty update is valid. World receives no update for a scene in which it is not selected.

The description remains unchanged. The separate scene summary remains in scene metadata and is not copied into World memory automatically.

## Scene items and usage

No scene metadata or message schema change is required: World is a participant ID, and its generated public action and narrator paragraph are stored as a normal structured character turn. World-specific generation returns a non-blank `action`; it is persisted with the existing `character_action_format: structured` marker. Actor ID, optional guidance, and both model IDs are retained for retry and display.

Use existing `character_action`, `narration`, and `character_memory_update` usage operations with World's character ID where required. Existing scene files do not require migration; existing character cards require the manual type migration described above.

## Persistence

Keep the existing atomic per-file writes and finish rollback behavior. Multi-file finish is not crash-transactional. Card writes must preserve unrelated hand-authored fields and the discriminator.
