#!/bin/bash
# Claude Code hook: PreToolUse, on Bash commands.
#
# The account tests drop everything in the database that TEST_DATABASE_URL
# names. This stops a command that gives them a database that is not on
# this machine. The tests refuse such a database too. This is the early
# stop, before the command starts.
#
# Exit 2 stops the command and tells Claude why. Exit 0 lets it go ahead.
INPUT=$(cat)

# Each TEST_DATABASE_URL=value in the command, with or without quotes. The
# input is JSON text, so a " arrives as \".
VALUES=$(printf '%s' "$INPUT" \
  | grep -oE "TEST_DATABASE_URL=(\\\\?[\"'])?[^\"' ;&|)\\\\]+" \
  | sed -E "s/^TEST_DATABASE_URL=\\\\?[\"']?//")

LOCAL='^postgres(ql)?://([^@/?]*@)?(localhost|127\.0\.0\.1|\[::1\])(:[0-9]+)?(/[^?]*)?$'

while IFS= read -r value; do
  case "$value" in
    postgres*|'$'*|'`'*) ;;     # an address, or something that becomes one
    *) continue ;;              # anything else is not an address
  esac
  if ! printf '%s' "$value" | grep -qE "$LOCAL"; then
    echo "Stopped: TEST_DATABASE_URL has to name a database on this machine (localhost). The account tests drop everything in the database they are given. Run scripts/test-all.sh: it makes a local scratch database." >&2
    exit 2
  fi
done <<< "$VALUES"
exit 0
