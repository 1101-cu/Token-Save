---
name: context-handoff
description: Create compact, durable handoff files when a conversation is becoming large, then resume work from the handoff with minimal context rereading.
---

# Context Handoff

Use this skill for long-running coding, research, or multi-step tasks where the visible conversation is growing quickly and the next agent needs a concise continuation point.

## Operating model

The skill cannot read the platform's exact token counter or delete messages from the current chat. Treat the trigger as a practical context-pressure signal based on the conversation becoming long, repeated context being reintroduced, or the model's context window approaching its limit. Do not claim that the chat history was deleted.

Keep a single handoff file at `.codex/context-handoff.md` in the active workspace. If the workspace is unavailable, use `context-handoff.md` in the current working directory. Keep it short enough to read in one pass, normally under 1,500 words.

When the host exposes a token estimate, keep the small pressure state at `.codex/context-pressure.json` and record samples with `scripts/context_handoff.py record`. The helper recommends a checkpoint when usage reaches 75 percent of a supplied context limit or when two consecutive samples grow by at least 1.5x. Adjust those thresholds only when the host's model context limit is known. Without token telemetry, use the context-pressure signals below as the fallback.

## Checkpoint workflow

1. Read the existing handoff file before starting work when it exists. Treat it as a continuation aid, then verify its claims against the workspace.
2. When context pressure is high, stop expanding the transcript and update the handoff file before continuing. Capture the user goal, acceptance criteria, decisions, constraints, current state, files changed, commands and test results, unresolved questions, and the exact next action.
3. Use `scripts/context_handoff.py` for atomic writes and validation when a structured update is convenient. A direct Markdown edit is acceptable when the handoff is already clear.
4. Re-read the resulting file and check that another agent can continue without access to earlier turns. Remove stale or duplicated details.
5. Continue from the handoff. If a fresh chat or platform compaction action is available, the user can start it with the handoff file as the only required context. Do not invent a command for compaction and do not imply that this skill can invoke one when the host does not expose it.

The pressure recorder is advisory. It does not read the live conversation, estimate tokens by itself, or delete chat history. A host integration must provide the token sample and the compaction or new-chat action.

## Handoff format

Use these headings, in this order:

```markdown
# Context Handoff

Updated: 2026-11-27T00:00:00+08:00

## Goal
...

## Acceptance criteria
- ...

## Current state
...

## Decisions and constraints
- ...

## Files and commands
- `path`: what changed or why it matters
- `command` - result

## Open items
- ...

## Next action
...
```

Write facts and actionable state. Preserve exact paths, identifiers, error messages, and pending decisions. Omit conversational filler, repeated explanations, and speculative plans that were not adopted.

## Safety and consistency

- Write the handoff atomically so a failed update does not leave a partial file.
- Do not put credentials, access tokens, or other secrets into the handoff. Replace them with a short marker and keep the secret in its original protected location.
- Keep the handoff as a current snapshot. Replace obsolete content instead of appending a transcript.
- Before treating a checkpoint as complete, ensure the file exists, is readable, and includes a concrete next action.

