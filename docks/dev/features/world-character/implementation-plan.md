# World Character: Implementation Plan

**Status**: Draft  
**Date**: 2026-12-22

The sequence below is a design-level roadmap, not a commitment to separate or merge particular pull requests. Existing cards require the manual migration described in [Storage](storage.md); each delivered change must keep migrated stories working and include its relevant tests.

1. **Validate the card contract.** Manually add types to existing cards and resolve discriminator conflicts. Require explicit card types, add invalid-configuration handling and single-World validation, and expose type information in character lists. No automated migration or missing-type fallback is planned.
2. **Support World play and history.** Enforce player/participant rules on the server. Add World-specific turn generation, narrator handling, and narration-only event-memory drafting while retaining the existing persistence, retry, finish, and usage paths.
3. **Connect the existing UI.** Exclude World from player selection while allowing participant selection, triggering, optional guidance, retry, and finish review using the current flow.
4. **Verify and document.** Run focused backend and frontend tests, including a deterministic full lifecycle and failure/privacy boundaries. Update the specific project documentation listed in [Implementation points](implementation-points.md). Manually evaluate a short story before deciding whether to expand the feature.

The first three milestones have dependencies and may need to ship together or behind a compatibility boundary: do not expose a World card in a way that lets users select it as an ordinary player or generate it with the ordinary character prompt.

## Acceptance checks

- Manually migrated ordinary cards and stories without World continue to work; missing or invalid types and malformed or duplicate World configuration are surfaced rather than silently accepted.
- A World participant is triggerable with or without guidance, but cannot be the player or be triggered when absent from the scene.
- World generation sees its description, history, and current narration, not scene context, summaries, raw actions, or structured internals. World memory drafts have the same narration-only boundary.
- A World turn can introduce a minor actor with correctly attributed speech and can be retried, edited, and deleted through existing controls.
- Finish includes World exactly when it is a participant; reviewed event updates persist and are available in a later scene. A participating World can receive a draft even if never triggered.
- Model failure does not append or replace a partial turn. Existing NPC behavior, usage recording, and finish behavior remain intact.
- A manual playthrough assesses pacing, continuity, actor boundaries, and subjective story quality; results guide later prompt iteration rather than imposing a numeric quality target.
