#!/bin/bash
# Claude Code hook: Stop (Claude is about to end its turn).
#
# When the code differs from main, this runs every test. A failed test
# sends Claude back to fix it, one time (exit 2). Exit 0 lets Claude stop.
# The tests on GitHub are the gate for a merge. This is the early one.
INPUT=$(cat)

# Claude already went back once because of this hook: let it stop now.
if printf '%s' "$INPUT" \
    | grep -qE '"stop_hook_active"[[:space:]]*:[[:space:]]*true'; then
  exit 0
fi
cd "${CLAUDE_PROJECT_DIR:-.}" 2>/dev/null || exit 0
[ -f scripts/test-all.sh ] || exit 0

CODE=('*.py' '*.sql' '*.html' requirements.txt)

# Nothing differs from main: nothing to test.
if git diff --quiet origin/main -- "${CODE[@]}" 2>/dev/null \
    && [ -z "$(git status --porcelain -- "${CODE[@]}" 2>/dev/null)" ]; then
  exit 0
fi

# This same state of the code passed before: do not test it again.
STATE=$({ git rev-parse HEAD
          git diff HEAD -- "${CODE[@]}"
          git ls-files --others --exclude-standard -- "${CODE[@]}" \
            | git hash-object --stdin-paths
        } 2>/dev/null | git hash-object --stdin)
PASSED="$(git rev-parse --git-dir 2>/dev/null)/tests-passed"
[ "$(cat "$PASSED" 2>/dev/null)" = "$STATE" ] && exit 0

OUT=$(bash scripts/test-all.sh 2>&1)
case $? in
  0) printf '%s\n' "$STATE" > "$PASSED" 2>/dev/null ;;
  1) { echo "Tests fail. Fix them before you finish. Run scripts/test-all.sh to see all of it."
       printf '%s\n' "$OUT" | grep -E '^(FAIL|ERROR): |^FAILED'
     } >&2
     exit 2 ;;
esac
exit 0
