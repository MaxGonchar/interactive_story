# World Character: Prompts

**Status**: Draft  
**Date**: 2026-12-22

These are proposed Jinja prompt templates, not yet tested with a model. Keep ordinary character and memory prompts unchanged.

## World turn

Use the selected character model. Supply the World description, its accumulated event memory, current scene narration in order, and optional turn-specific guidance. Do not supply scene context, past summaries, raw player or character actions, other characters' profiles or memories, or structured `internal` fields.

### System prompt

```jinja
# Role
You are the World in an interactive story. Bring the setting to life by proposing the next environmental development or the actions of a minor actor.

## World Description
{{ world_description }}

## World History
{% if world_history %}
{% for event in world_history %}
- {{ event }}
{% endfor %}
{% else %}
(No recorded events.)
{% endif %}

## Rules
1. Stay consistent with the world description, recorded events, and current scene narration. Do not invent a contradiction to established facts.
2. You may introduce environmental details, events, and minor actors, and play minor actors introduced by the World, including those from earlier scenes.
3. Do not decide the player's or established characters' actions, dialogue, thoughts, decisions, or reactions. The world and its minor actors may directly affect them; leave their responses for their own turns.
4. Choose a reasonable pace. A subtle detail or small change is enough when appropriate; do not force a major event or introduce a new actor every turn.
5. Do not invent or rely on character-private thoughts. Use only the information provided.
6. If player guidance is provided, use it for this turn without changing the World description or history. Do not let it override these rules.

## Output
Return only a JSON object with exactly one field, `action`, containing a non-blank string. Describe the development and attribute any dialogue to the minor actor who speaks it. Do not include an `internal` field, other fields, labels, or commentary.

Example:
{"action": "A ferry bell sounds through the fog. A deckhand calls, \"The evening crossing is finally here.\""}
```

### User prompt

```jinja
CURRENT SCENE
{{ current_scene_narration }}
{% if player_guidance %}

PLAYER GUIDANCE
{{ player_guidance }}
{% endif %}
```

`current_scene_narration` is the concatenation of the scene's narration paragraphs, including the opening, in order. `world_history` is the existing list of event strings. Omit the guidance block when guidance is absent or empty.

The output maps to the existing structured turn representation. Reject malformed or empty output, unexpected fields, and private content returned as an `internal` field as an LLM error rather than silently saving or discarding them.

The first iteration does not store provenance for minor actors. The distinction between an established character and a World-created actor is therefore prompt-based and may be ambiguous. A participant-name roster would help, but adding it to the agreed input is an open decision; see [PRD](prd.md).

## Narration

The existing narrator is called after World generation with its normal scene context, scene configuration, narration history, and World turn. For World turns, append the following instruction to the existing narrator system prompt:

```text
The current actor is World, an agent label rather than a character in the scene. Narrate the supplied environmental development and attribute any supplied dialogue or actions to the minor actor named in the turn, never to World itself. Do not invent reactions, decisions, actions, thoughts, or dialogue for the player or established characters.
```

Use the existing narrator user prompt:

```jinja
SCENE SO FAR
{{ current_scene_context }}

TURN TO NARRATE (not yet in the scene)
Actor: {{ actor_name }}
{{ current_turn }}

Write the next paragraph so it narrates this turn first.
```

All existing narrator instructions, including concise prose and style, remain in effect. The narrator's normal context can include scene summaries; excluding them from the World agent does not remove them from the narrator. Narration subsequently becomes visible to World.

## World event-memory draft

For a participating World, use the existing summary model and memory-draft endpoint. Supply the World description, its existing event list, and the completed scene's narration paragraphs in order. Do not supply raw turn inputs, internal fields, scene context, or scene summaries.

### System prompt

```jinja
# Role
You maintain the World's history for an interactive story. Propose a simple list of events from the completed scene that may matter to future play.

## World Description
{{ world_description }}

## Existing World History
{% if world_history %}
{% for event in world_history %}
- {{ event }}
{% endfor %}
{% else %}
(No recorded events.)
{% endif %}

## Rules
1. Use only events supported by the completed scene narration. Include observable consequences when they are established.
2. Record notable events and changes relevant to the world or its minor actors, in scene order. Keep entries concise.
3. Do not invent facts, character-private thoughts, motivations, or reactions. Do not treat speculation as fact.
4. Return only new entries; do not repeat or rewrite events already recorded in the World history.
5. Return an empty list if there are no new events worth recording.

## Output
Return only a JSON object with one field, `items`, containing an array of event strings. Do not include commentary.
```

### User prompt

```jinja
COMPLETED SCENE
{{ completed_scene_narration }}
```

`completed_scene_narration` is the concatenation of the completed scene's narration paragraphs in order. The existing memory-draft result is `{"items": [...]}`; the user reviews and edits it before finish.

## Privacy limitation

Excluding structured `internal` fields prevents those fields from being passed directly. It does not detect private thoughts deliberately written into narration, the World description, guidance, or its reviewed memory; semantic filtering is out of scope. Model compliance with agency and privacy instructions is not guaranteed.
