---
name: fix-bug
description: Fix a bug test-first. Reproduce it with a failing test, find the root cause, make the minimal fix, keep the regression test, add a known-defects entry if the bug was inherited from the legacy system, and prepare a PR. Use when the user reports a bug, an error, a failing test or unexpected behaviour, or when implement-card triages a bug card as S.
argument-hint: "<bug description, card id or issue number>"
---
# Fix a bug

1. **Understand:** restate the bug as expected vs. actual, with the steps. If it comes from a card, read it with `work-items` (repro steps, attachments, linked items). Ask for missing details (environment, user type, request, payload) rather than guessing. Check logs with the `operations` skill (read-only).
2. **Branch** `fix/<card-or-slug>` from the up-to-date main branch.
3. **Reproduce with a failing test** at the lowest level that shows it (unit → integration → component → E2E). Run it with `kit-test` and confirm it fails **for the right reason**. If it can't be reproduced, stop and report what you tried.
4. **Root cause:** explain why it happens in one paragraph. Look for the same pattern elsewhere (grep) and list other occurrences; fix them only if they are the same bug. If the cause is in a shared package or a sibling service, say so: the fix belongs there (`shared-packages`), and this repo gets at most a guarded workaround the user agrees to.
5. **Minimal fix** following the layer rules. No drive-by refactors.
6. **Verify:** the new test passes; the touched suites pass (`kit-test`); lint and format are clean; run the app or the function and confirm.
7. **Record:** if the bug mirrors legacy behaviour, add or update `DEF-##` / `SEC-##` in `docs/legacy/known-defects.md`. For a security bug, have the **`security-auditor`** agent review the fix. Add a CHANGELOG entry under `Fixed` when the repo keeps one.
8. Commit `fix(<area>): <summary>` with the card link (`AB#1234` or `Fixes #12`) and, if the brief is kept in the commit, the short brief. Push and open the PR as in `implement-feature` (Reviews section, merge rules).
