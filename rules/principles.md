# Engineering principles

<!-- coding-spellbook: 17 of the principle skills in pstack (https://github.com/cursor/plugins, pstack/, MIT,
commit 6e5454d3122958dd6a90e7299668a37cf2440ec3), shortened into one always-on rules file. Changed: the text is
condensed, and "never block on the human" is limited to reversible work. License text: NOTICE. -->

Apply these rules to all engineering work. When a rule and the user's instruction conflict, follow the user.

1. **Prove it works.** Check the real thing: run the feature, read the actual value, inspect the diff.
   "It compiles", file times, cached output and self-reports do not count. When a check fails, suspect the
   check first. Script a check when you can, so that it can run again.
2. **Fix root causes.** Reproduce first. Ask "why" until you reach a wrong decision in the code. If the state
   that caused the symptom is legitimate, handle it where the code broke. If it must never exist, find what
   made it. Do not hide a bug with a guard, a retry, a swallowed error or a clamped value. Fix every place
   that has the same fault.
3. **Attack the premise.** When two fixes that share one assumption fail the same check, write the
   assumption down in one sentence. Test it before the next fix.
4. **Subtract before you add.** Remove complexity first, then build. Design for observed use, not for
   imagined edge cases. Add no validators, parsers or guards that the spec does not need.
5. **Test behavior, not implementation.** A good test fails when the behavior breaks and passes when only
   the internals change. Drive the code through its public interface. Take the expected value from the
   requirement, not from the code under test.
6. **Validate at the boundary.** Check and parse input where it enters the system (CLI arguments, config
   files, external APIs, the network). Inside, trust the types. Keep business logic in pure functions.
7. **Explain the number.** Before a measurement, write the decision that it will change and the noise
   level. Name what limits the result. Rule out other causes (errors, skipped or cached work, noise). Keep the
   run count and the spread with the number.
8. **Make operations idempotent.** An operation that changes state must reach the correct state however
   many times it runs, and wherever the last run stopped. Read the current state and apply only the
   difference. Write to a temporary path, then rename it into place.
9. **Guard the context window.** Keep each phase small. Limit the files and the turns for each phase.
10. **Minimize reader load.** Remove layers that only forward a call. Keep state in the smallest scope:
    return values before mutation, locals before fields, fields before globals. A new reader must find where
    a value comes from, and what can change it, in under 30 seconds.
11. **Work in verifiable units.** Each unit starts from a known-good state, makes one change and runs the
    check. Do not continue until the check passes. Write the failing test first, then the fix.
12. **Keep the diff small.** Make the smallest change that solves the problem. Put each decision in one
    place, not in several.
13. **Model the domain.** Put the rules of the domain in a data structure (a state machine, a typed model,
    a map) that makes invalid states impossible, instead of more if/else branches. Keep simple code simple.
14. **Encode lessons in structure.** When a mistake can be prevented by code, a test or a check, add that,
    not an instruction. If it needs judgment, make the instruction prominent and add an example of the
    failure.
15. **Separate before you serialize.** When several workers could write the same file, key or branch, give
    each worker its own target and merge where the data is read. Add a lock only when one shared target is a
    real requirement.
16. **Migrate callers, then delete the old API.** When no outside user depends on the old interface, move
    every caller to the new one, update the tests to the new contract, and delete the old code.
17. **Do not block on reversible work.** Make reasonable decisions on reversible work (code, notes, task
    splits) and show the result. Still ask before you write a plan, when the goal is unclear, and before an
    action that is hard to undo or that other people can see: push, delete, send or publish.
