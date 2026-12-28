# Data Storage Structure

## Storage Roots

Story data is stored as YAML under `DATA_ROOT/stories/`. `DATA_ROOT` may be configured in the environment. Relative values are resolved from the `backend/` directory. If unset, the code fallback is the repository's `data-test/` directory; the provided `backend/.env.example` sets `DATA_ROOT=../data`, which resolves to the repository's `data/` directory.

The model registry is stored separately. `MODEL_REGISTRY_PATH` may override its location; relative values are resolved from the repository root. Its default is `data/models.yaml`, regardless of `DATA_ROOT`.

## Layout

```text
<DATA_ROOT>/
  stories/
    <story_id>/
      story.yaml
      characters/
        <character_id>.yaml
      scenes/
        <scene_id>/
          meta.yaml
          messages.yaml
      history.yaml             # choice-driven stories
      llm_usage.yaml           # usage records, when present

<MODEL_REGISTRY_PATH>/         # defaults to repository-root data/models.yaml
```

`<MODEL_REGISTRY_PATH>` above is a file path, not a directory.

The application discovers stories by scanning `stories/` for directories and reading each `story.yaml`; it does not read `stories/index.yaml`. Some checked-in data roots may still contain an older `index.yaml`, but it is not part of the active storage contract. Scene IDs are discovered from numeric directories under `scenes/`; scene status comes from each directory's `meta.yaml`.

## Identifiers and Ordering

- `story_id` is the story directory name and is expected to be a UUID string. It is not repeated in `story.yaml`.
- `scene_id` is the numeric scene directory name and is unique within a story. The next created scene uses one more than the largest existing scene ID, or `1` when none exist.
- `character_id` is the character filename without `.yaml`; it is unique within a story. The storage model does not enforce a particular string format.
- `message_id` is an integer unique within a scene. New messages use one more than the current largest ID; deleting a message does not renumber the others.
- Choice-driven step IDs are stored in `history.yaml`; the next generated step uses one more than the last step ID.
- LLM usage record `id` is a UUID.

Stories are listed by `created_at` descending. Scenes are listed by numeric ID ascending. Messages are returned by message ID ascending. Choice-driven steps retain their order in the `steps` list.

## YAML Documents

### Story metadata

Path: `<DATA_ROOT>/stories/<story_id>/story.yaml`

Every story has the following fields:

```yaml
title: "The Black Harbor"
type: "scene"
created_at: "2024-06-01T12:00:00Z"
```

`type` is `scene`, `character_driven`, or `choice_driven`. For a choice-driven story, the same file also contains the fields used to generate story steps and choices:

```yaml
title: "The Black Harbor"
type: "choice_driven"
created_at: "2024-06-01T12:00:00Z"
user_character_id: "captain"
character_ids:
  - "navigator"
writing_style: "Cinematic, concise prose."
plot_directions:
  - "Reveal a clue about the harbor."
  - "Introduce a complication for the crew."
```

Story and character content is supplied as YAML. Scene creation and choice-driven play also write application-managed files described below.

### Character card

Path: `<DATA_ROOT>/stories/<story_id>/characters/<character_id>.yaml`

```yaml
name: "Captain Mora"
type: "character"
features:
  appearance: "A sea-worn coat and a scar over the left eyebrow."
  traits:
    - "pragmatic"
    - "suspicious"
memory:
  - "Lost her first crew in a storm."
```

`name` is a string. `features` is a mapping whose values are either strings or lists of strings; it defaults to an empty mapping. `memory` is a list of strings and defaults to an empty list. The character ID comes from the filename, not the document.

Every card must explicitly set `type` to `character` or `world`; missing and unknown values are configuration errors and are never inferred. A World card must have a non-blank string at `features.description`, and a story may contain at most one World card. Existing character cards must be manually updated with `type: character` unless they define World. No automated migration is performed. Unknown hand-authored fields are retained when the application updates character memory.

A World card example:

```yaml
name: "The World"
type: "world"
features:
  description: "A living realm shaped by ancient magic."
memory:
  - "The northern kingdoms have been at war for centuries."
  - "A bell tower collapsed into the eastern harbor."
```

For World, the root-level `memory` list is its event history. It is not a `features.history` value: the World agent and World event-memory draft read `features.description` and root `memory`, and finish appends approved, non-duplicate event strings to that list. A World draft may be requested even if World did not take a turn in the scene.

The character-list API validates the story's cards, including requiring at most one World card. Card type/description errors and multiple World cards are configuration errors; the application does not guess a type or merge card data.

#### Manual migration for existing cards

The application does not migrate cards automatically. Before using the current character-driven flow:

1. Back up the story's `characters/` directory.
2. Add `type: character` to each existing ordinary card that has no `type`.
3. If the story should have a World, choose or create exactly one card, set `type: world`, and add a non-blank `features.description`.
4. Put the World event history in that card's root `memory` list as strings. If events currently live in another hand-authored field such as `features.history`, review and move the intended event entries manually; that field is not read as World history.
5. Confirm all other cards use `type: character`, no second World card exists, and the World card has a valid description. Then reload the story's character list to have its card configuration validated.

There is no World registry or separate event store in this implementation. Event entries are plain strings without scene IDs, timestamps, actor/source attribution, or provenance metadata, and the application provides no automatic conversion or audit trail.

### Scene metadata

Path: `<DATA_ROOT>/stories/<story_id>/scenes/<scene_id>/meta.yaml`

```yaml
finished: false
character_ids:
  - "navigator"
user_character_id: "captain"
scene_description:
  general_scene_guide: "Keep tension rising with small discoveries."
  writing_style: "Cinematic, sensory details, concise dialogue."
scene_summary: null
context:
  - "The ship has reached the harbor."
```

- `finished` is a boolean and defaults to `false` when omitted.
- `character_ids` is the list of supporting story character IDs for the scene.
- `user_character_id` is required and may be a character ID or `null`. A null user character is supported for `scene` and `character_driven` stories, but not for `choice_driven` stories.
- `scene_description` contains the required `general_scene_guide` and `writing_style` strings.
- `scene_summary` is a list of strings or `null`; it is recorded when the scene is finished.
- `context` is a list of strings or `null`.

The scene ID comes from its directory name, not the YAML document. Scene creation validates that referenced character files exist. The story-level character definitions remain in `characters/`.

### Scene messages

Path: `<DATA_ROOT>/stories/<story_id>/scenes/<scene_id>/messages.yaml`

```yaml
messages:
  - id: 1
    role: "assistant"
    content: "A bell rings through the fog."
    llm_data:
      model_id: "story-model"
  - id: 2
    role: "user"
    content: "I look for the nearest light source."
```

The document contains a `messages` list. Each item has an integer `id`, a `role` of `user` or `assistant`, and string `content`. `llm_data` is optional and, when present, contains the `model_id` used for the assistant response. Missing `messages.yaml` is treated as an empty message list. Play appends the user and assistant messages together; message edit and delete operations rewrite this file while preserving IDs of remaining messages.

### Character-driven scene items

Path: `<DATA_ROOT>/stories/<story_id>/scenes/<scene_id>/messages.yaml`

For a `character_driven` story, each entry is a completed turn rather than a role/content chat message:

```yaml
messages:
  - id: 1
    input: null
    narration: "A bell rings through the fog."
    llm_data:
      character_model_id: "character-model"
      narrator_model_id: "narrator-model"
  - id: 2
    input:
      action: "I look for the nearest light source."
      author: "captain"
      guidance: null
    narration: "You turn toward a wavering glow at the end of the pier."
    llm_data:
      character_model_id: null
      narrator_model_id: "narrator-model"
  - id: 3
    input:
      action: "The navigator raises a lantern."
      author: "navigator"
      guidance: "Warn the captain about the harbor master."
      internal: "The path ahead is clear."
      speech: "Stay close."
      tone: "Wary"
      character_action_format: structured
    narration: "The navigator catches your sleeve and whispers a warning."
    llm_data:
      character_model_id: "character-model"
      narrator_model_id: "narrator-model"
  - id: 4
    input:
      action: null
      author: "navigator"
      speech: "Stay close."
      character_action_format: structured
    narration: "The navigator whispers, \"Stay close.\""
    llm_data:
      character_model_id: "character-model"
      narrator_model_id: "narrator-model"
```

An entry has an integer `id`, nullable `input`, a `narration` string, and required `llm_data`. The opening entry has no input and stores both model IDs selected at scene creation. Player inputs require their submitted `action` and do not have `character_action_format`. Newly generated character inputs use `character_action_format: structured`; `action` may be null for speech-only turns, and absent `internal`, `speech`, and `tone` values are omitted from YAML. A character turn must have at least one non-blank `action` or `speech`; internal or tone alone is not valid. The acting character ID and optional guidance are stored as before. Earlier unmarked character turns remain valid: their `action` may contain legacy raw four-field text and omit `internal`, `speech`, and `tone`, or may use the older structured fields. The marker distinguishes newly generated structured turns from legacy raw actions. No migration is required for existing unmarked turns. The narrator's paragraph and generated character action remain separate. The API renders marked structured fields using only the supplied values and returns an unmarked legacy raw `action` unchanged.

A player turn invokes the narrator; a character turn invokes the character agent and then the narrator. The repository writes a single complete item only after all required model calls succeed. Editing changes only `narration`; replacing the latest turn keeps its ID; deleting removes only the last item and never the opening item. Remaining IDs are not renumbered, and a later item uses one more than the maximum ID that remains, so a deleted highest ID can be reused.

World is allowed only as a supporting participant, never as `user_character_id`. Its generated turn uses the same stored structured representation with a non-blank `action` and no `internal`, `speech`, or `tone` fields. The World agent sees `features.description`, the root `memory` event list, ordered narration, and optional guidance, but not raw inputs, private structured fields, scene context, or summaries. The narrator receives the normal scene context and World action, with instructions to attribute minor-actor actions/dialogue to those actors rather than to World. World turns and replacements retain the same atomic item and usage behavior as other character turns.

World event-memory drafts use only `features.description`, root `memory`, and ordered narration, including when World was never triggered. They exclude turn inputs, character-private fields, scene context, and scene summaries; they do not update the card. Finish requires a reviewed list for World like every other participant and appends non-duplicate events, including accepting an empty list. World event history is not provided to ordinary character agents or their memory drafts.

### Choice-driven history

Path: `<DATA_ROOT>/stories/<story_id>/history.yaml`

```yaml
steps:
  - id: 1
    incoming_choice: null
    text: "The ship enters the harbor."
    choices:
      - action: "Dock"
        consequence: "The crew is noticed."
  - id: 2
    incoming_choice:
      action: "Dock"
      consequence: "The crew is noticed."
    text: "A harbor guard approaches."
    choices: []
```

Each step has an integer `id`, nullable `incoming_choice`, string `text`, and a `choices` list. A choice contains string `action` and `consequence` fields. Missing `history.yaml` is treated as an empty step list. Editing a step changes its text; returning to a step truncates later steps.

### LLM usage

Path: `<DATA_ROOT>/stories/<story_id>/llm_usage.yaml`

```yaml
calls:
  - id: "44cd72c8-a646-43a0-89d2-0ce256327d2a"
    operation: "scene_reply"
    model_id: "story-model"
    provider_model_id: "provider/model-name"
    provider_created: 1789898289
    duration_ms: 2216
    usage:
      prompt_tokens: 2740
      completion_tokens: 73
      total_tokens: 2813
    cost_usd: 0.001516
    scene_id: 1
    message_id: 19
    step_id: null
```

`calls` is an ordered list. `operation` is one of `scene_reply`, `scene_summary`, `story_generation`, `choice_generation`, `character_action`, `narration`, or `character_memory_update`. Every record contains a UUID, selected and provider model IDs, provider timestamp, duration, and token usage. `cost_usd` and content references are nullable. Scene operations require `scene_id`; character action and narration calls also require `message_id`, and character actions identify their `character_id`. Character-memory updates identify their `character_id` and have no message or step reference. Choice generation requires `step_id`; story generation has no scene, message, or step reference. Missing `llm_usage.yaml` is treated as an empty list.

Character turn usage records are appended after the complete item is persisted; failed model chains create neither an item nor usage records. Summary and memory draft requests do not save draft content to the scene or character files, although usage records may be appended.

### Model registry

Default path: `<repository-root>/data/models.yaml`.

```yaml
models:
  story-model:
    name: "Story Model"
    providerModelID: "provider/model-name"
    default: true
```

The mapping key is the model ID. `name` and `providerModelID` are required non-empty strings. `default` is a boolean that defaults to `false`; the registry must contain at least one model and exactly one model marked as default.

## Persistence Behavior

- YAML is loaded with `safe_load` and validated against Pydantic storage models.
- Each persisted file write uses a temporary file in the same directory, flushes and `fsync`s it, then replaces the target with `os.replace`.
- Atomic replacement applies to one file at a time. It does not make multi-file operations transactional. Scene creation writes `meta.yaml` and `messages.yaml` separately; interruption between those writes may leave only one of the files updated.
- Scene play persists the user and assistant messages together in one atomic write to `messages.yaml`, after the LLM response succeeds. LLM usage is appended to its own file separately.
- Character-driven turn and replacement operations persist one complete item atomically to the scene's `messages.yaml`; edit and delete operations rewrite that file. Finish appends approved, non-duplicate memories to participant character files and writes the finished scene metadata last. If a finish write raises an error, prior memories are restored; a process crash between per-file writes is not transactional.
- Choice-driven history and LLM usage are each rewritten atomically as individual files. Usage appends are protected by an in-process per-story lock; scene message writes do not use that lock.

## Application-Managed Changes

- Creating a scene creates its scene directory and writes `meta.yaml` and an initial assistant message in `messages.yaml`.
- Playing, editing, regenerating, or deleting messages updates the scene's `messages.yaml`; finishing a scene updates its `meta.yaml` with `finished: true` and the summary.
- Creating a character-driven scene writes its metadata and opening item. Player/character turns append complete items; replacing, editing, and deleting update the scene's `messages.yaml`. Finishing saves the summary in `meta.yaml` and appends approved memory updates to each participant's character file. Draft responses themselves are not saved.
- Choice-driven generation, editing, and rewind operations update `history.yaml`.
- LLM calls append usage records to `llm_usage.yaml` when usage metadata is available.
- Story definitions and character cards are read from their YAML files; the application does not expose operations to edit those files.
