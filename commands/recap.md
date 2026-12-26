---
name: recap
description: Re-explain what just happened in plain language, at a chosen depth
---

# Recap

The previous explanation did not land. Re-explain the work from this session in
plain language. `$ARGUMENTS` may name a depth or a target — honor it:

| Argument | Meaning |
|---|---|
| *(empty)* | Recap the most recent unit of work |
| `newgrad` | Assume no familiarity with this project's domain or vocabulary |
| `why` | Focus on the reasoning and the alternatives rejected, not the mechanics |
| `changes` | Focus only on the file-by-file ledger of what changed |
| anything else | Treat it as the specific thing that was not understood |

## Rules for this response

1. **Do not re-run the work.** Read files only to check a fact you are unsure
   of. This is an explanation task, not an implementation task.

2. **Do not repeat the earlier phrasing.** It already failed. Re-explain from a
   different angle — if the first pass led with findings, lead with the walk
   from action to consequence instead.

3. **Zero undefined terms.** Every domain term, internal symbol, and
   project-coined noun gets a plain-language gloss at first use. No exceptions,
   even for terms used earlier in the session.

4. **Structure, in this order:**
   - **In one sentence** — what happened, jargon-free.
   - **The walk** — action → what it changed → why that matters, in order. This
     is the part that was missing.
   - **What changed** — the file ledger (`| File | What it does now | What
     changed |`).
   - **Why this way** — chose X over Y because Z, and what the tradeoff costs.
   - **What is still open** — anything unverified, assumed, or deferred. Say so
     plainly rather than implying completeness.

5. **Be honest about gaps.** If part of the work was not verified, or an
   assumption was made and never checked, this is the response that says so.

Then ask which part still is not clear, and offer to go deeper on that one part.
