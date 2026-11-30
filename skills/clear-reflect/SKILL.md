---
name: clear-reflect
description: Batch mining pass over agent history that turns repeated waste into proposed principles, guards, or scripts.
---

# Clear reflect

`clear-reflect` mines pi session history for waste, such as oversized tool results and commands re-run after compaction, and proposes guards.

It never applies them. Nothing edits a skill or hook without a human or a fresh card.

## Use

From this skill's directory:

```bash
scripts/mine
```

It reads pi sessions under `~/.pi/agent/sessions` touched in the last 14 days and prints a summary. `--help` lists the options. It exits nonzero when it finds no sessions, so an empty report never reads as "all clear".

## Detectors

### Oversized tool results

Tool results over 20K chars, grouped by command shape and ranked by carry: the result's tokens times the later turns that resend it before the next compaction. A guard can cap, filter, or redirect the output to a file.

### Repeated identical commands

The same bash command run 3 or more times in one session. Repeats that span a compaction are listed first: they are the signature of state lost in compaction.

### Context amplification

Sessions over 1M input-side tokens (fresh, cache read, and cache write) with more than 200 input-side tokens per output token, and their share of total spend. In these, resending the context did the spending. The usual guards are turn budgets and durable handoffs.

### Unused skills

Skills in `~/.agents/skills` that no session opened, either by reading a file under the skill's directory or through a `<skill name="...">` prompt expansion, with each skill's catalog cost (name plus description length). Seasonal skills show up too, so check before pruning.

## On each finding

1. Read the report and the affected session.
2. **Actionable and local:** a guard (a size cap, a memoization check, a pre-compaction snapshot) fits in one file and one test. Draft the guard and open a card for it.
3. **Broad or structural:** the pattern touches multiple harnesses or needs a schema change. Report it and let a human route it.
