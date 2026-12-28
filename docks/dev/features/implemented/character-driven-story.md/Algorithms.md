# Character-Driven Story Algorithms

This document describes the implemented character-driven story algorithms.

## 1. Create a Scene

Validate the optional player character, supporting participants (no duplicates, none equal to the player character), required scene inputs, and selected agent models. World may be a supporting participant but cannot be the player. Character cards require an explicit `type: character` or `type: world`; World also requires a non-blank `features.description`, and the character-list operation rejects stories with more than one World card. Reject creation while another scene is active. Initialize the scene with its opening narrator paragraph; that item's `llm_data` stores the two models selected at creation.

## 2. Build Agent Context

An ordinary character agent receives the character's profile (`features` only), its accumulated memories (root-level `memory`), the narration of the current scene, and optional guidance. A World agent instead receives only `features.description`, its root `memory` event history, ordered narration, and optional guidance; it does not receive turn inputs, internal fields, scene context, or summaries. The narrator receives the scene's `context` as story context, scene configuration, ordered narration, and the current turn in one user message. Structured character output is parsed and validated before the narrator receives the available fields; private `internal` is never narrated.

## 3. Process a Player Turn

Pass the player's action, dialogue, or reaction to the narrator, then store the resulting paragraph and the input needed to correct or replace the turn.

## 4. Process a Character Turn

For an ordinary character participant, generate a structured turn using its profile, memories, current scene context, and optional guidance. Require non-blank `action` or `speech`; pass the supplied public fields and private `internal` as narrator context, with instructions not to reveal the private field. Store the generated fields, guidance, and resulting paragraph as one turn.

For World, generate one non-blank `action` from its description, recorded events, ordered scene narration, and optional guidance; reject extra output fields. Call the normal narrator with this action and the usual scene context, plus the World-specific instruction to attribute minor-actor actions and dialogue to those actors rather than to World. World does not choose established characters' responses. The API represents World as a character actor identified by its card ID.

## 5. Handle Generation Failure and Retry

Retry is whole-turn. If the character call or the narration fails, nothing is persisted and no usage is recorded; the player resubmits the same request, which re-runs both calls, so a retried character action may differ. No intermediate output is retained, so a retry cannot add a duplicate visible turn. Usage records are written only after the completed turn is persisted.

## 6. Edit a Paragraph

Replace the displayed narration for a selected turn without changing its input, generated character action, turn identity, or position in the scene.

## 7. Delete the Last Turn

Remove the latest turn. Remaining turn identifiers are not renumbered, and the next created turn uses the maximum remaining ID plus one. The opening paragraph cannot be deleted. The scene context is unaffected, because narration history is read from the remaining turns.

## 8. Regenerate the Last Turn

Replace the latest turn using its restored input as a starting point, allowing the player to change the actor, text or guidance, and models before submitting. The agents' scene history excludes the replaced turn. Keep the existing paragraph until replacement succeeds. The opening paragraph has no turn input and cannot be regenerated.

## 9. Finish a Scene

Generate a scene summary and a memory update for each participant (including the player character, if assigned), allow review and edits, then persist the approved results and mark the scene finished. An ordinary character's memory draft follows that character's experience and private-thought rules. A World event-memory draft is available even if World took no turn and uses only its description, existing event history, and ordered scene narration; it excludes turn inputs, private fields, context, and summaries. Drafts are unsaved, and an empty World update is valid. Finish requires exactly one update list for every participant; it appends non-duplicate updates to each card's root `memory`, writes scene metadata last, and restores prior memories if a write fails. Generation uses the configured `SUMMARY_MODEL`.

## 10. Create the Next Scene

Initialize a subsequent scene using the story's characters and their saved memories, while keeping the finished scene unchanged. The creation form pre-fills the context (previous context plus the summary), the writing style and the opening paragraph (the previous scene's last narration), and derives the default models from the previous scene's turns.

## Algorithm Diagrams

### Scene Lifecycle

```mermaid
flowchart TD
	A[Story and character definitions exist] --> B[Configure and create scene]
	B --> C[Save opening narrator paragraph]
	C --> D[Active scene]

	D --> E{Player chooses operation}
	E -->|Player turn| F[Submit player action]
	E -->|Character turn| G[Select participating character and optional guidance]
	G -->|Ordinary character| I[Generate structured character turn]
	G -->|World| W[Generate World action from description, event history, narration, guidance]
	F --> H[Generate narrator paragraph]
	I --> X[Generate narrator paragraph without private thoughts]
	W --> Y[Generate narrator paragraph with World attribution rule]
	H --> J[Save completed turn]
	X --> J
	Y --> J
	J --> K{Continue, correct, or finish?}

	K -->|Continue| D
	K -->|Edit paragraph| L[Update narration in place]
	L --> D
	K -->|Delete last turn| M[Remove latest turn]
	M --> D
	K -->|Regenerate last turn| N[Stage last turn input and selections]
	N --> E
	K -->|Finish| O[Generate summary and character memory proposals]
	O --> P[Review and edit proposals]
	P --> Q[Save summary and memories; mark scene finished]
	Q --> R[Create next scene using saved character memories]
	R --> C
```

### Turn Generation and Recovery

```mermaid
flowchart TD
    A[Submit actor input and model selections] --> B{Player acts?}
    B -->|Yes| C[Generate narration from scene context and player input]
    C --> D{Narration succeeds?}
    D -->|No| E[Persist nothing; keep input for whole-turn retry]
    D -->|Yes| M[Generated paragraph is ready]

    B -->|No| F{Ordinary character or World?}
    F -->|Ordinary character| G[Generate structured character turn]
    G --> H{Character action succeeds?}
    H -->|No| E
    H -->|Yes| I[Generate narration from scene context and public action]
    I --> J{Narration succeeds?}
    J -->|No| K[Discard generated output; persist nothing; retry whole turn]
    J -->|Yes| M

    F -->|World| W[Generate one action from description, event history, narration, guidance]
    W --> X{World action succeeds?}
    X -->|No| E
    X -->|Yes| Y[Generate narration with World attribution instruction]
    Y --> Z{Narration succeeds?}
    Z -->|No| K
    Z -->|Yes| M

    M --> N{New turn or regeneration?}
    N -->|New turn| O[Append completed turn]
    N -->|Regeneration| P[Replace targeted turn]
    O --> Q[Return visible narrator paragraph]
    P --> Q
```
