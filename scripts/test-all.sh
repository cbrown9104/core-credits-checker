#!/bin/bash
# Runs every test:  scripts/test-all.sh
#
# In a Claude cloud session it also starts the PostgreSQL that comes with
# the machine and makes a scratch database on it, so the account tests run
# and are not skipped. Those tests drop everything in the database they are
# given, and they refuse a database that is not on this machine.
#
# Exit code: 0 every test passed, 1 a test failed, 3 the tests could not be
# set up.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 3

# The app's pinned packages go in .venv (it is in .gitignore), so they do
# not replace the packages the machine came with.
# shortcut: a changed pin in requirements.txt is not installed into a .venv
# that is there. Delete .venv after you change a pin.
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv || { echo "Could not make .venv." >&2; exit 3; }
fi
if ! .venv/bin/python -c 'import flask, psycopg, openpyxl, reportlab' 2>/dev/null; then
  .venv/bin/pip install --quiet -r requirements.txt \
    || { echo "Could not install requirements.txt." >&2; exit 3; }
fi

if [ "${CLAUDE_CODE_REMOTE:-}" = "true" ] && [ -z "${TEST_DATABASE_URL:-}" ]; then
  service postgresql start >/dev/null 2>&1 \
    || { echo "Could not start PostgreSQL." >&2; exit 3; }
  # Both lines fail without harm when the role and the database are there.
  su postgres -c "psql -qc \"CREATE ROLE tester LOGIN PASSWORD 'tester'\"" >/dev/null 2>&1
  su postgres -c "createdb -O tester scratch" >/dev/null 2>&1
  export TEST_DATABASE_URL=postgresql://tester:tester@localhost/scratch
fi
if [ -z "${TEST_DATABASE_URL:-}" ]; then
  echo "No database: the account tests are skipped. See README.md, Tests." >&2
fi

.venv/bin/python -m unittest discover -s tests || exit 1
.venv/bin/python -m unittest test_part_number || exit 1
