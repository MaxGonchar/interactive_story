# Feature: Optional Character Turn Fields

**Status**: Draft
**Date**: 2026-12-21

## Summary

Allow a character agent to omit parts of its structured turn when they are not appropriate for the character or situation. A turn must still contain an observable action or speech. This lets, for example, an animal act without speaking, while preserving the existing failure behavior for unusable model responses.

## Value

- Avoid failing otherwise usable turns because a character does not speak, have a tone, or express an internal thought.
- Keep character-driven play consistent with the character and scene rather than forcing every output into four populated fields.
- Succeed when action-only, speech-only, and other valid partial turns can be narrated, saved, reloaded, and used in later scene operations without losing provided content.

## Scope

### In scope for the first iteration

- Make `internal`, `action`, `speech`, and `tone` individually optional in character-agent output.
- Treat omitted, `null`, empty, and whitespace-only values as absent. Preserve other strings, including literal strings such as `"None"` or `"N/A"`, as content.
- Require at least one non-blank `action` or `speech`. `internal` or `tone` alone does not make a valid turn.
- Pass the available fields to the narrator without requiring or inventing missing action, dialogue, thoughts, or tone.
- Preserve existing turns, player turns, replacement behavior, and private-thought handling.
- Log invalid character turns with useful context, and retain the existing failure response and no-partial-save behavior.

### Out of scope

- Automatic retries, model-specific JSON repair, or accepting invalid field types.
- Per-character configuration, new character-card fields, or frontend controls.
- Changing whether private thoughts are included in the existing API response.
- Defining whether tone applies specifically to speech or to nonverbal behavior; tone is simply optional for now.

## User Flow

1. The user triggers a participating character, optionally providing guidance.
2. The character agent returns the fields appropriate to that turn. For example, an animal may provide an action but no speech.
3. If at least one of action or speech is non-blank, the narrator receives the provided turn and generates a paragraph without inventing omitted components.
4. The completed item is saved and displayed as usual. Subsequent character and memory generation can use the scene without exposing one character's private thoughts to another.
5. If neither action nor speech is provided, generation fails. The user receives the existing LLM error and can retry manually; no new item is saved. A failed replacement leaves the original item unchanged.

## API Changes

- No new endpoints or request fields. Turn submission, replacement, and scene reads keep their existing response shapes.
- `character_action` remains a string for character turns. For newly generated structured turns it renders only the supplied fields, including `internal` when present, as it does today for fully populated turns.
- Existing legacy raw actions continue to be returned unchanged. Player and opening items continue to return `character_action: null`.
- An unusable character-agent response returns the existing `502 llm_error`; failed turns and replacements do not persist an item or record model usage.

## Data Changes

- In character-driven `messages.yaml`, allow `input.action` to be null for a speech-only character turn. Player actions remain required. Omit absent optional `internal`, `speech`, and `tone` values on write, consistent with current storage.
- Mark newly generated structured character inputs with an optional `character_action_format: structured` field. The marker distinguishes a new action-only turn from an older raw action, which can otherwise have the same YAML shape. It is not added to player inputs or existing data.
- Existing unmarked structured turns and legacy raw actions remain readable and retain their current rendering and private-thought handling. No migration is required.

For example:

```yaml
input:
  author: "navigator"
  guidance: null
  action: null
  speech: "Stay close."
  character_action_format: structured
```

## Backend Changes

- **Character agent and output model**: accept omitted or null fields, normalize blank strings to absent, validate that action or speech remains, and continue treating malformed structured output and wrong field types as LLM errors. Update the prompt and format instructions so unavailable fields may be omitted or null rather than fabricated.
- **Turn service and logging**: pass the partial output to the narrator and storage. For an invalid turn, log the story, scene, character, generation stage, and reason without adding generated content to the error log. Existing opt-in LLM prompt/response logging remains unchanged.
- **Domain, storage models, and repository**: support nullable character actions and the structured-format marker; preserve player-action validation and read/write compatibility with existing messages.
- **Rendering and narrator prompt**: render every provided field for marked structured turns, even when other fields are absent. Keep existing unmarked turn rendering unchanged. Make clear that omitted fields are not permission to invent their content; preserve the rule that internal thoughts must not be narrated.
- **Character and memory context**: handle absent action or internal fields without errors, preserve available public content and narration, and keep internal thoughts private to their author in future character and memory contexts. Preserve legacy raw-action parsing; do not mistake a marked new action for legacy raw text.
- **Tests**: cover action-only and speech-only turns, absent/null/blank combinations, rejected empty or internal-only turns, malformed or wrong-type output, narrator input, persistence and reload, replacement failure, legacy compatibility, and private-thought isolation.

## Frontend Changes

None expected. The timeline displays narration, and the API response shape remains unchanged.

## Documentation Updates

Update these existing documents when implementing the feature; this design does not change them:

- `docks/dev/requirements.md`: describe valid partial character turns, the action-or-speech minimum, and unchanged failure and privacy behavior.
- `docks/dev/endpoints.md`: update the character-turn output description to cover omitted fields, partial `character_action` rendering, and failure when neither action nor speech is present; retain the legacy and private-thought API notes.
- `docks/dev/data_storage_structure.md`: document nullable character actions, the structured-format marker, omitted optional fields, and compatibility with existing stored turns.

No update to `docks/dev/progect_structure.md` is expected: the existing components retain their responsibilities. No existing document under `docks/project/` describes character-driven play, so no change there is required for this slice.

## Open Questions

- Whether tone should eventually have a more specific meaning for speech versus nonverbal behavior.

## Risks

- A model may use literal placeholder text instead of omitting a field; it is passed through as text and may influence narration.
- A narrator may still invent missing content despite prompt instructions; tests can verify inputs and instructions but cannot guarantee model behavior.
- Legacy raw actions and new partial turns need distinct handling so that rendering and private-thought isolation do not regress.
- A valid turn can contain private thoughts alongside public action or speech. The narrator is instructed not to reveal them, but the existing API still includes them inside `character_action`.
