# Feature: World Character

**Status**: Draft  
**Date**: 2026-12-22

## Summary

Add an optional World character to character-driven stories. When triggered, World contributes environmental developments and minor actors, giving the setting an active role without replacing the player, established characters, or narrator. This is a small experiment using the existing scene, turn, and memory-review flow.

## Value

The current character-driven flow depends on player actions and individual character reactions. World can introduce developments that neither source would otherwise initiate. Success is ultimately subjective: play should feel like a better story, with engaging developments, reasonable pacing, consistency, and preserved character agency.

## Scope

- At most one manually authored World card per story; existing stories need not have one.
- Select World as a scene participant, not as the player. It can only be added when creating a scene.
- Trigger it like an NPC, with optional turn-specific guidance and the existing character and narrator model selections.
- World can introduce and control environmental events and minor actors it introduces, including recurring ones in later scenes.
- World may directly affect established characters, but does not choose their actions, dialogue, thoughts, decisions, or reactions.
- A contribution may be subtle; it need not introduce a major event or actor on every turn.
- Give World its own reviewed, accumulated list of events. World receives a memory draft for any scene in which it is a participant, even if never triggered.
- Keep the separate scene summary and the existing narrator, correction, replacement, and finish workflows.

### Out of scope

Multiple World cards, adding participants to an active scene, automatic World turns, in-app card editing, structured world-state simulation, a minor-actor registry, and gameplay changes to other story modes. The required character-card type and manual migration apply across story modes.

## User Flow

1. Manually add a type to existing character cards, then prepare a World YAML card alongside them.
2. When creating a character-driven scene, optionally select World among its participants. It is not available as the player.
3. During play, select World in the existing actor selector, optionally provide guidance, and trigger it.
4. The World agent proposes a development; the narrator incorporates it into the next paragraph. The user and other characters respond on their own turns.
5. At finish, review the scene summary and each participant's memory draft, including World's event list. The existing finish operation saves the approved entries.
6. In a later scene that includes World, its saved history supports continuity, including recurring minor actors.

For example, a bell sounds in a fogbound harbor and a World-introduced deckhand announces a delayed ferry's arrival. The player and an established companion decide their own reactions.

## Design and Context

- [API](api.md) describes the additive character-list field and reuse of the character-driven endpoints.
- [Storage](storage.md) describes the card types and manual migration.
- [Prompts](prompts.md) defines the World turn and event-memory inputs and boundaries.
- [Implementation points](implementation-points.md) maps changes and documentation impact.
- [Implementation plan](implementation-plan.md) describes milestones and verification.

## Risks and Open Questions

- LLM instructions cannot guarantee agency, pacing, attribution, or consistent identification of minor actors. Evaluate actual stories and revise prompts after the experiment.
- Only narration, not raw character actions or internal fields, is sent as current-scene context to World. User-authored narration can nevertheless contain private information; no automatic semantic filtering is planned.
- The scene's editable context can contain prior summaries and is excluded from World prompts. The narrator still receives its normal context, and its resulting narration is subsequently visible to World.
- The prompt has no actor registry. Whether to provide a participant-name roster solely to help identify protected characters remains open; it would add metadata beyond the agreed World context.
- Event history can grow, conflict with later narration, or omit a detail needed for continuity. No compaction or automatic conflict resolution is included.
