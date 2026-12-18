---
name: ship-check
description: Use when a change to core-credits-checker is ready for a pull request, before the push. Also use when the owner asks if a branch is ready to merge.
---

# Ship check

## Overview

The owner merges each pull request himself, and he is not a programmer. This
check makes the branch safe to merge. It also gives him a description that he
can read.

Do the steps in order. If a step fails, fix the cause. Then start again at
step 1.

## Steps

1. Run `bash scripts/test-all.sh`.
   - Each suite must end with `OK`.
   - `OK (skipped=...)` or "No database" means that the account tests did not
     run. Do not continue until they run.
2. Run `git diff --name-only origin/main` and
   `git ls-files --others --exclude-standard`. The two lists together are the
   changed files and the new files.
3. If a list has `accounts/schema.sql`, `accounts/db.py`,
   `accounts/preflight.py`, `Dockerfile`, `Procfile` or `requirements.txt`,
   give the lists to the `schema-deploy-reviewer` subagent.
4. If a list has `app.py`, or a file in `accounts/`, `shortage/` or
   `templates/`, give the lists to the `store-isolation-reviewer` subagent.
5. If the session cannot start a subagent, read the file of that reviewer in
   `.claude/agents/`. Do its checks yourself.
6. Fix each "Must fix" finding. Then start again at step 1.
7. Read each new test. Its data must be made up. The repo is public.
8. If the change alters what a person sees or does, update that section of
   `README.md`.
9. Write the pull request description in the format below.

## Pull request description

Write for a parts manager. Use plain words. Put no file name and no code in
the first three parts.

```markdown
## What changes

- One line for each thing that a person who uses the site will notice.
- Write "Nothing that a user will notice" when that is true.

## How to check it on the live site

1. A numbered step for each action. Use lettered sub-steps (a, b, c).
2. Give the result to expect after each step.

## Does it need a deploy?

Yes or no, and the reason. Say if the database tables change.

## For the record

- Each changed file and the reason.
- Tests: the last line of each suite from `bash scripts/test-all.sh`.
- Each reviewer finding and what you did about it.
```

## Common mistakes

| Mistake | Correction |
|---|---|
| `OK (skipped=...)` taken as a pass | The account tests did not run. Get them to run. |
| Tests run before the last edit | Run the script again after the last edit. |
| A reviewer finding left for later | Fix each "Must fix" finding before the push. |
| A merge or a deploy at the end | Stop at the pull request. The owner merges. A deploy needs his word, because a deploy stops a run that is in progress. |
