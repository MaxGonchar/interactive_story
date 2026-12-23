# World Character: Implementation Points

**Status**: Draft  
**Date**: 2026-12-22

## Backend

- `models/storage.py` and `models/domain.py`: require an explicit card type with no fallback; validate World description and carry the discriminator through reads and writes without discarding manually maintained fields.
- `repositories/character_repository.py`: detect multiple World cards and invalid local configuration explicitly; retain the normal memory-append and rollback mechanisms.
- `api/routers/characters.py` and `models/api.py`: add the character-list type. Maintain the existing fields and response wrapper.
- `character_driven_scene_creation_service.py` and dependency wiring: validate participant existence and reject World as player on the server, not just in the UI. Ensure the single-World rule is enforced on relevant character-driven entry points, not only in the character-list UI.
- `character_driven_scene_turn_service.py`: route World turns to a World-specific generator while reusing model selection, participation checks, complete-item persistence, replacement, usage recording, and error semantics.
- `llm/`: add World-specific turn and memory prompt construction and structured parsing; adapt World narration so minor-actor speech is correctly attributed. Share existing model factory and completion infrastructure where suitable.
- `character_driven_scene_memory_service.py`: choose the World memory prompt for World participants. Keep draft response, configured model, logging, and finish contract unchanged.
- `character_driven_scene_finish_service.py`: continue requiring exactly the scene participants, including World, and persist reviewed events through the character repository.

Do not pass the normal character agent's context builder through unchanged: it includes public actions and the owner's prior internal content. For World, explicitly construct narration-only context. Likewise, do not use the normal memory transcript, which includes turn inputs and owner internals.

## Frontend

- `NewCharacterScenePage.jsx`: retain World in participant choices and exclude it from the player selector using the returned type.
- `CharacterScenePage.jsx`, `TurnComposer.jsx`, and finish review: use the existing selected participant, guidance, retry, and per-participant memory flow. Adjust labels only if needed for clarity; do not create a separate play workflow.
- Preserve behavior for manually migrated stories with no World card and ordinary characters.

## Documentation updates when implemented

These changes are not part of this design-writing task:

| Document | Specific update |
|---|---|
| `docks/dev/requirements.md` | Add optional World participation, agency boundaries, event memory, and World turn behavior to character-driven requirements and domain terms. |
| `docks/dev/endpoints.md` | Document character-list `type`, World player validation, and reuse of turn, replacement, memory-draft, and finish contracts. |
| `docks/dev/data_storage_structure.md` | Require the card discriminator, document manual migration, and add the World description and history, at-most-one rule, and turn/usage persistence. |
| `docks/dev/progect_structure.md` | Update the actual World prompt/client and dispatch responsibilities and character-driven request flow. |
| `docks/dev/features/implemented/character-driven-story.md/llm_agents.md` | Update the agent descriptions to distinguish World input, narrator handling, and event-memory drafting. |
| `docks/dev/features/implemented/character-driven-story.md/Algorithms.md` | Add World selection, turn dispatch, and participant memory behavior if this historical algorithm doc is maintained as a current reference. |

No `docks/project/` document currently describes character-driven play: the existing documents cover scene-driven and choice-driven modes. Their behavior is unchanged, so do not update them merely because they are related. A new project-level character-driven behavior document is optional, not required for this experiment.

## Verification

Cover manually migrated cards, missing or invalid types, invalid or duplicate World configuration, server-side player rejection, scene selection, normal NPC behavior, World turn and replacement, and failure atomicity. Capture prompts with sentinel values to demonstrate that World turn and memory requests contain the intended narration and history but not scene context, summaries, raw actions, or internal fields. Check speaker attribution in the World narrator prompt, and verify reviewed memory is persisted only for participating World cards.

Exercise the browser-facing participant selection and end-to-end trigger/finish/reload flow using existing frontend tests and backend functional tests with deterministic model clients. Finally, manually try a short story with an actual model: prompt compliance and story quality cannot be proven by deterministic tests.
