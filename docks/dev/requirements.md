# Product Requirements

## Purpose

Interactive Story is a local application for playing and progressing interactive stories. It supports scene-based, character-driven, and choice-driven stories, with language models used to generate story content and responses.

The application is for a single user working with story content available on their local machine. Editing the underlying story and character definitions is done outside the application.

## Supported Capabilities

### Stories and scenes

See [`docks/project/scene_driven_story_play.md`](../project/scene_driven_story_play.md) for the full scene-based story play flow, from scene creation through play, correction, and finishing.

### Choice-driven stories

See [`docks/project/choice_driven_story_play.md`](../project/choice_driven_story_play.md) for the full choice-driven story play flow, from choice generation through step selection and branching back.

### Character-driven stories

- Character-driven story definitions and character cards are prepared as YAML files outside the application.
- The user creates a scene by selecting an optional player character, participating characters, context, narrative direction, writing style, opening narration, and character/narrator models. Only one unfinished scene may exist per story.
- World participation is optional. A story may have at most one World card, and World may participate only as a supporting character, never as the player character. A World turn proposes environmental developments or minor-actor actions; it does not choose established characters' responses.
- Each scene is a timeline of narrator paragraphs. The player can submit an action or trigger one of the scene's participating characters with optional guidance. A player turn calls the narrator; a character turn calls the character agent and then the narrator.
- The World agent receives only its description, its recorded event history, ordered scene narration, and optional guidance. Its output contains only a non-blank action; the narrator also receives the normal scene context and attributes minor-actor actions and dialogue to those actors rather than to World.
- A character agent may omit or return null for any of its internal, action, speech, or tone fields. A character turn is usable only when action or speech contains non-blank text; internal or tone alone is insufficient. Empty and whitespace-only values are treated as absent.
- When useful, character-agent internal content may include a turn-specific `IMMEDIATE DESIRE` and one or more applicable `CURRENT INTERNAL STATE` dimensions. Unsupported or inapplicable sections and dimensions should be omitted, and `internal` should be omitted when neither type of content is appropriate.
- The user can replace the latest turn, edit any paragraph's narration, and delete only the latest turn. The opening paragraph can be edited but cannot be replaced or deleted.
- The user can generate unsaved summary and character-memory drafts, edit them in the client, and finish the scene by submitting the reviewed summary and one memory-update list per participant. Finishing appends new, non-duplicate memory entries and marks the scene finished.
- A participating World can receive an event-memory draft even without a World turn. Its draft uses only the World description, existing event history, and ordered scene narration; raw inputs, internal fields, scene context, and summaries are excluded. An empty World update is valid at finish.
- World event history is stored separately from scene narration in the World card's root `memory` list. It is not ordinary character memory and is not included in other characters' agent context.
- Finished scenes remain readable but do not accept turns, edits, deletes, or drafts. A later scene can use the accumulated character memories.
- A character's own prior internal thoughts inform that character's future turns and memory generation. They are never narrated or included in another character's context. The API continues to return internal thoughts embedded within the existing `character_action` string, not as a separate field; narration remains available to all character and memory contexts.
- A World card requires an explicit `type: world` discriminator and a non-blank `features.description`; ordinary cards require `type: character`. Missing or unknown card types are configuration errors, not inferred from card contents.

### Reference data

- The user can view the characters available in a story and choose them when creating a scene.
- The user can view configured language models and use the configured default or select another available model.

## Behavioral Requirements

- A story has one of three progression modes: scene-based, character-driven, or choice-driven. The user experience and progression rules depend on the story's mode.
- A scene is either active or finished. New scene messages, message edits, and message deletions are not accepted for a finished scene.
- Editing a message changes its content without changing its role. Deleting messages does not renumber the remaining message identifiers.
- If a scene-play language-model call fails, the attempted user message and assistant response are not added to scene history.
- Finishing a scene records its summary and prevents further scene play or message changes.
- In character-driven play, player and character turns are saved as one complete item only after all required language-model calls succeed. Failed calls do not append or replace an item.
- Character turns without a non-blank action or speech, and malformed character-agent output, fail with the existing LLM error behavior; they do not save an item or record model usage. A failed replacement leaves the original item unchanged.
- Replacing a character-driven turn changes the latest item in place only after generation succeeds. Editing changes only the narrator paragraph; deleting removes only the latest item, and never the opening item.
- Character-driven summary and memory drafts are not saved by draft requests. Finishing requires a non-empty summary and memory updates for exactly the participating characters; duplicate memory entries are not appended.
- Returning to an earlier choice-driven step removes steps that follow it.

## Quality Requirements

### Local performance targets

These are target limits for a local environment, excluding frontend rendering and external language-model provider outages where applicable. They are not a claim that performance has been measured or certified.

- Story and scene reads: p95 response time of 500 ms or less.
- Scene play, from user message submission to assistant response: p95 of 20 seconds or less, excluding provider outages.
- Application startup to healthy state: 10 seconds or less.

### Reliability and operations

- Persisted changes must be written atomically so an interrupted write does not leave partial or corrupted story data.
- Invalid requests must receive deterministic client-error responses with useful error details.
- A failed language-model operation must not leave the affected scene or choice progression partially updated.
- Logs must provide structured records for requests, validation failures, persistence failures, and language-model failures.

## Current Limitations

- The application does not create or edit story definitions or character cards; those are prepared outside the application.
- The application is intended for local, single-user use and does not provide multi-user collaboration or account management.

## Domain Terms

- **Story**: a narrative with a title, story type, and progression. Scene-based stories contain ordered scenes; choice-driven stories contain ordered steps.
- **Character**: a story character definition that can be assigned to a scene.
- **World**: an optional, participant-only card that proposes environmental developments or minor-actor actions. Its event history is stored in its own root `memory` list and is separate from ordinary character memory.
- **World event history**: durable event strings accumulated in the World card's `memory` list and used only by the World agent and its event-memory draft agent.
- **Scene**: a playable episode in a scene-based or character-driven story, with context, writing guidance, participating characters, and an active or finished status.
- **Message**: a user or assistant entry in a scene's ordered conversation.
- **Story item**: a character-driven scene entry containing the turn input or character action, narrator paragraph, and model metadata.
- **Scene summary**: a summary recorded when a scene is finished and available as context for later scenes.
- **Choice**: an action and its consequence offered as a way to progress a choice-driven story.
- **Step**: a segment of a choice-driven story, containing story text and any choices available to continue.
