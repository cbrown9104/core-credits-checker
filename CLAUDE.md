# core-credits-checker

Core return auditor for CDJR parts managers. It is a Flask app. Render builds
it from `main` with the `Dockerfile`.

`README.md` describes each tool and its rules. Read the section for a tool
before you change that tool.

## Run the tests

Run `bash scripts/test-all.sh` before you say that a change is done.

- The script runs the two suites: `tests/` and `test_part_number.py`.
- In a Claude cloud session it starts PostgreSQL and makes a scratch database.
  Then no test is skipped.
- Each suite must end with `OK`. `OK (skipped=...)` is not a pass: the
  account tests did not run.
- Exit code 1 is a failed test. Exit code 3 means that the script could not
  set up the tests.

Keep the test database local. The account tests drop everything in the
database that `TEST_DATABASE_URL` names. Never set `TEST_DATABASE_URL` to the
live database, or to an address that is not `localhost`.

A Stop hook in `.claude/settings.json` runs the script when the code changed.
Claude Code does not run repository hooks in each kind of session. Run the
script yourself.

## Layout

| Path | Contents |
|---|---|
| `app.py` | Quick Check, the Full Reconciliation page, the run and file calls |
| `recon/` | The reconciliation engine: OCR, shipper, credit memo, master, outputs |
| `accounts/` | Store accounts: sign-in, stores, saved master, history, database, start-up check |
| `shortage/` | Shortage Check: Mopar invoices against DMS receipts |
| `templates/` | The pages |
| `tests/`, `test_part_number.py` | The tests (`unittest`) |
| `scripts/test-all.sh` | The one command that runs every test |
| `.claude/` | Hooks, skills and reviewers for Claude Code |

## Rules that must hold

### The paperwork

- Match a shipper line to a credit on the control ticket. Never match on the
  part number.
- Show unclaimed and unpaid cores with the oldest shipment first. A person
  can then pick a different sort.
- DealerCONNECT is the authority for part number, amount and warranty claim.
  The master is the authority for the shipment date.

### One store never sees a different store

- `accounts.web._before` runs before each request. It does the sign-in check,
  the page token check and the store check. Do not skip it. Do not do its work
  a second way in a route.
- Take the store from `g.store['id']`. Do not take a store id from a form
  field, a query string or a path. The owner pages and `switch_store` are the
  only exceptions, and they check the person first.
- A function that reads or changes store data has a `store_id` parameter, and
  its query filters on it.
- `run_file` and `run_zip` in `accounts/storage.py` have no `store_id`. Call
  them only after `get_run(run_id, store_id)` found the run.
- A form contains `{{ form_guard() }}`. A script call sends the headers from
  `guardHeaders()`.
- A new page is for a signed-in person of one store. Add its endpoint to
  `PUBLIC` or `STORE_FREE` in `accounts/web.py` only when the owner asks for
  that.
- An admin action calls `_need_admin()` or checks `is_admin()` first. An
  owner action calls `_need_owner()` first.

### The database

- `accounts/schema.sql` runs in full on the live database when the file
  changes. Each statement must be safe to run again.
- Use only `CREATE TABLE IF NOT EXISTS`, `CREATE [UNIQUE] INDEX IF NOT EXISTS`
  and `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`.
- Never add `DROP`, `DELETE`, `TRUNCATE`, or a change to a column that is
  there.

### The server

- The server has one worker. A run lives in the memory of that worker. A
  deploy stops a run that is in progress.
- Never print or log a secret. `accounts/db.py` takes the password out of each
  database message. Keep that.

### Test data

- The repo is public. Each test uses made-up tickets, parts, amounts, stores
  and people.
- Never add a real scan, credit memo, invoice, dealer code or name.

## Code style

- The `Dockerfile` uses Python 3.11. `requirements.txt` pins each package.
  Change a pin only when the task needs it. Then delete `.venv`. The test
  script makes it again with the new pin.
- Use single quotes. Keep a line to about 79 characters. Match the file around
  your change.
- Do not reformat a file. Do not run an auto-formatter.
- Write docstrings, comments and page text in plain words. A parts manager
  reads the pages.
- A test name is a sentence about the behavior, for example
  `test_one_store_never_sees_another_stores_work`.
- Each new behavior gets a test in the same pull request.

## Pull requests and deploys

- Work on a branch and open a pull request. The owner reads and merges each
  pull request. Never merge. Never push to `main`.
- The owner is a parts manager, not a programmer. Write the pull request text
  in plain words.
- GitHub runs the tests on each pull request (`.github/workflows/tests.yml`).
  A pull request with a failed test is not ready.
- A deploy restarts the server. Ask the owner before a deploy.
- The owner enters the secrets (`DATABASE_URL`, `RESEND_API_KEY`) in the
  Render dashboard. Never read, print or set them.

## Skills and reviewers in this repo

- `/ship-check`: use it before each pull request.
- `/misread-to-test`: use it when a store reports that the app read a document
  wrong.
- `store-isolation-reviewer`: use it when a change touches a route, a query or
  a form.
- `schema-deploy-reviewer`: use it when a change touches
  `accounts/schema.sql`, `accounts/db.py`, `accounts/preflight.py`, the
  `Dockerfile` or `requirements.txt`.
