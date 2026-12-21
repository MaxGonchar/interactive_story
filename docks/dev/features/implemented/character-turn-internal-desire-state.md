# Feature: Character Turn Internal Desire and State

**Status**: Implemented
**Date**: 2026-12-21

## Summary
Clarify the character agent's plain-text `internal` content by prompting it to optionally identify the character's immediate desire for the current turn and applicable parts of their current internal state. This is a prompt-only change: the existing model response and API JSON shapes remain unchanged.

## Value
- Helps make character turns coherent by making their immediate motivation and relevant inner state clear.
- Supports character-driven story play without requiring every character to have human-like emotions, thoughts, or beliefs.
- Success means these details help a turn feel coherent when relevant, without the model inventing or forcing inapplicable psychology.

## Scope
- In scope for first iteration:
  - Update the character-agent prompt to request optional, clearly labeled `IMMEDIATE DESIRE` and `CURRENT INTERNAL STATE` sections within the existing plain-text `internal` value.
  - Define immediate desire as what the character wants to happen in this particular turn, not a long-term goal.
  - Treat internal-state dimensions (such as emotions, thoughts, beliefs, or tensions) as optional. Include only dimensions that suit the character and are supported by its profile and the current moment.
  - Omit inapplicable or unsupported sections; omit `internal` entirely if neither section has appropriate content.
  - Playtest and refine the prompt based on generated turns.
- Out of scope:
  - Changes to model response or API JSON schemas, stored data, frontend behavior, or narrator behavior.
  - Requiring every section or internal-state dimension on every turn.
  - Adding character goals that persist beyond the current turn.

## User Flow
1. The user triggers a character for a turn, optionally with guidance.
2. The character agent generates its existing structured response. When appropriate, the `internal` text uses the optional `IMMEDIATE DESIRE` and `CURRENT INTERNAL STATE` labels.
3. The application handles and presents the response as it does today. The user playtests the result and can correct or refine the prompt later.

## API Changes
None. Keep the existing response JSON shape, including `character_action`; do not add fields or change how the existing string is returned.

## Data Changes
None. The existing optional `internal` value remains plain text; no YAML shape or migration changes are required.

## Backend Changes
- `backend/app/llm/templates/character_driven/character_agent_system.j2`: update prompt instructions for the optional, labeled internal content. Keep the existing output schema and format instructions.

## Frontend Changes
None.

## Documentation Updates
- `docks/dev/requirements.md`: clarify that a character's internal content may include an optional, turn-specific immediate desire and applicable internal-state details, and that the model should omit unsupported or inapplicable details.
- `docks/dev/features/implemented/character-driven-story.md/llm_agents.md`: update the character-agent output-format description to match the current structured response and the new optional internal sections.
- `docks/dev/endpoints.md`: no update needed; the API contract and response shape do not change.
- `docks/dev/data_storage_structure.md`: no update needed; the stored shape does not change.
- `docks/dev/progect_structure.md`: no update needed; no modules or responsibilities change.
- `docks/project/`: no update needed; the existing behavior documents do not describe character-driven turns.

## Open Questions
- Which character types and situations best expose cases where an internal-state dimension is inapplicable? Refine the prompt through playtesting.

## Risks
- Prompt instructions cannot guarantee that the model will always omit inapplicable or unsupported details; playtesting may reveal cases that need clearer wording.
- The model may overstate an immediate desire or blur it with an action. Keep the desire turn-specific and review examples during playtesting.
