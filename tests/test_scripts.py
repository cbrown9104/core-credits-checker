"""Tests for the helper scripts: scripts/test-all.sh (the one command that
runs every test) and the Claude Code hooks in .claude/hooks.

Each script is run for real and judged by its exit code and by what it
prints. The projects they run against are made up, in a temporary folder.

Run:  python -m unittest discover -s tests -v
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASH = shutil.which('bash')
NEEDS_BASH = unittest.skipUnless(
    BASH and os.name == 'posix', 'needs bash on Linux or macOS')

PASSES = ('import unittest\n\n\nclass T(unittest.TestCase):\n'
          '    def test_it(self):\n        self.assertEqual(1, 1)\n')
FAILS = PASSES.replace('(1, 1)', '(1, 2)')


def write(path, text, runs=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as fh:
        fh.write(text)
    if runs:
        os.chmod(path, 0o755)


def run(script, cwd, env, stdin=''):
    """(exit code, everything the script printed)."""
    r = subprocess.run([BASH, script], cwd=cwd, env=env, input=stdin,
                       capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


@NEEDS_BASH
class TestTestScript(unittest.TestCase):
    """scripts/test-all.sh. The Stop hook and the tests on GitHub go by
    its exit code, so a failed test must never come out as 0."""

    def project(self, tests=PASSES, part_number=PASSES, venv=True):
        """A made-up project with a copy of the script in it."""
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        shutil.copytree(os.path.join(ROOT, 'scripts'),
                        os.path.join(d, 'scripts'))
        write(os.path.join(d, 'tests', 'test_one.py'), tests)
        write(os.path.join(d, 'test_part_number.py'), part_number)
        write(os.path.join(d, 'requirements.txt'), '')
        if venv:
            # stands in for .venv: this same Python, which has the packages
            write(os.path.join(d, '.venv', 'bin', 'python'),
                  f'#!/bin/sh\nexec "{sys.executable}" "$@"\n', runs=True)
        return d

    def go(self, d, **more):
        env = dict(os.environ, CLAUDE_CODE_REMOTE='', **more)
        env.pop('TEST_DATABASE_URL', None)
        return run(os.path.join(d, 'scripts', 'test-all.sh'), d, env)

    def test_every_test_passing_is_exit_0(self):
        code, said = self.go(self.project())
        self.assertEqual(code, 0, said)

    def test_a_failed_test_is_exit_1(self):
        code, said = self.go(self.project(tests=FAILS))
        self.assertEqual(code, 1, said)

    def test_a_failed_test_in_the_second_suite_is_exit_1_too(self):
        code, said = self.go(self.project(part_number=FAILS))
        self.assertEqual(code, 1, said)

    def test_tests_that_cannot_be_set_up_are_exit_3_not_a_failed_test(self):
        d = self.project(venv=False)
        # a python3 that cannot make the .venv folder
        write(os.path.join(d, 'bin', 'python3'), '#!/bin/sh\nexit 1\n',
              runs=True)
        code, said = self.go(d, PATH=os.path.join(d, 'bin') + os.pathsep +
                             os.environ['PATH'])
        self.assertEqual(code, 3, said)


def hook(name, said_to_it, **env):
    """Run one hook the way Claude Code does: its input on stdin."""
    return run(os.path.join(ROOT, '.claude', 'hooks', name), ROOT,
               dict(os.environ, **env), said_to_it)


def bash_call(command):
    """What Claude Code hands a hook before it runs a Bash command."""
    return json.dumps({'session_id': 'abc', 'hook_event_name': 'PreToolUse',
                       'tool_name': 'Bash',
                       'tool_input': {'command': command}})


@NEEDS_BASH
class TestDatabaseGuardHook(unittest.TestCase):
    """.claude/hooks/guard-test-db.sh stops a Bash command that points the
    account tests at a database that is not on this machine. Exit 2 stops
    the command, exit 0 lets it go ahead."""

    RUN = ' python -m unittest discover -s tests'

    def test_a_command_that_names_no_test_database_goes_ahead(self):
        for command in ('ls -la', 'scripts/test-all.sh',
                        'echo $TEST_DATABASE_URL', 'unset TEST_DATABASE_URL',
                        'TEST_DATABASE_URL= scripts/test-all.sh',
                        'grep -n "TEST_DATABASE_URL=" README.md',
                        'echo "set TEST_DATABASE_URL=<your scratch address>"'):
            code, said = hook('guard-test-db.sh', bash_call(command))
            self.assertEqual(code, 0, f'{command}: {said}')

    def test_a_scratch_database_on_this_machine_goes_ahead(self):
        for address in ('postgresql://tester:tester@localhost/scratch',
                        '"postgresql://u:p@127.0.0.1:5432/scratch"',
                        "'postgres://localhost/scratch'"):
            command = 'TEST_DATABASE_URL=' + address + self.RUN
            code, said = hook('guard-test-db.sh', bash_call(command))
            self.assertEqual(code, 0, f'{command}: {said}')

    def test_a_database_that_is_not_local_stops_the_command(self):
        local = 'TEST_DATABASE_URL=postgresql://t:t@localhost/scratch true; '
        for command in (
                'TEST_DATABASE_URL=postgresql://u:p@dpg-abc123-a.db.example.'
                'invalid/live' + self.RUN,
                'TEST_DATABASE_URL="postgresql://u:p@db.example.invalid/live"'
                + self.RUN,
                "export TEST_DATABASE_URL='postgres://u@db.example.invalid/"
                "live' && scripts/test-all.sh",
                # the live address, copied from another setting
                'TEST_DATABASE_URL=$DATABASE_URL scripts/test-all.sh',
                'TEST_DATABASE_URL="$(cat live-address.txt)"' + self.RUN,
                # "localhost" somewhere in the address is not enough
                'TEST_DATABASE_URL=postgresql://u@localhost.example.invalid/'
                'scratch' + self.RUN,
                'TEST_DATABASE_URL=postgresql://u:localhost@db.example.'
                'invalid/live' + self.RUN,
                'TEST_DATABASE_URL=postgresql://u@localhost/live?hostaddr='
                '10.0.0.5' + self.RUN,
                # a local one first does not excuse the next one
                local + 'TEST_DATABASE_URL=postgresql://u@db.example.invalid'
                '/live' + self.RUN):
            code, said = hook('guard-test-db.sh', bash_call(command))
            self.assertEqual(code, 2, f'{command}: {said}')
            self.assertIn('TEST_DATABASE_URL', said, command)

    def test_input_it_cannot_read_does_not_stop_every_command(self):
        for said_to_it in ('', 'not json at all'):
            code, said = hook('guard-test-db.sh', said_to_it)
            self.assertEqual(code, 0, said)


@NEEDS_BASH
class TestStopHook(unittest.TestCase):
    """.claude/hooks/tests-before-stop.sh runs the tests when Claude ends a
    turn with the code changed. Exit 2 sends Claude back to work, exit 0
    lets it stop."""

    STOP = '{"session_id":"abc","hook_event_name":"Stop",' \
           '"stop_hook_active":false}'
    FAILED = ('FAIL: test_it (test_one.T.test_it)\n'
              'Ran 3 tests in 0.001s\n\nFAILED (failures=1)\n')

    def project(self, exit_code, prints='', changed=True):
        """A made-up repository whose scripts/test-all.sh notes each run,
        prints what it is told to, and ends with the given exit code."""
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        write(os.path.join(d, 'app.py'), 'x = 1\n')
        write(os.path.join(d, 'prints'), prints)
        write(os.path.join(d, 'scripts', 'test-all.sh'),
              '#!/bin/sh\ncd "$(dirname "$0")/.."\necho ran >> runs\n'
              f'cat prints\nexit {exit_code}\n', runs=True)
        for args in (('init', '-q'), ('add', '-A'),
                     ('commit', '-q', '-m', 'start'),
                     ('update-ref', 'refs/remotes/origin/main', 'HEAD')):
            # its own name, and no signing: nothing of this machine's git
            # set-up decides if the made-up commit works
            subprocess.run(['git', '-C', d, '-c', 'user.name=t', '-c',
                            'user.email=t@example.invalid', '-c',
                            'commit.gpgsign=false', *args],
                           check=True, capture_output=True)
        if changed:
            write(os.path.join(d, 'app.py'), 'x = 2\n')
        return d

    def stop(self, d, said_to_it=STOP):
        return hook('tests-before-stop.sh', said_to_it, CLAUDE_PROJECT_DIR=d)

    def runs(self, d):
        try:
            with open(os.path.join(d, 'runs')) as fh:
                return len(fh.readlines())
        except OSError:
            return 0

    def test_a_failed_test_sends_claude_back_and_names_the_test(self):
        d = self.project(1, self.FAILED)
        code, said = self.stop(d)
        self.assertEqual(code, 2, said)
        self.assertIn('FAIL: test_it (test_one.T.test_it)', said)
        # a failure is not remembered: the next turn is tested again
        code, said = self.stop(d)
        self.assertEqual((code, self.runs(d)), (2, 2), said)

    def test_passing_tests_let_claude_stop_and_are_not_run_twice(self):
        d = self.project(0)
        self.assertEqual(self.stop(d)[0], 0)
        self.assertEqual(self.stop(d)[0], 0)
        self.assertEqual(self.runs(d), 1)
        write(os.path.join(d, 'app.py'), 'x = 3\n')
        self.assertEqual(self.stop(d)[0], 0)
        self.assertEqual(self.runs(d), 2)

    def test_claude_is_never_sent_back_twice_in_a_row(self):
        d = self.project(1, self.FAILED)
        for again in (self.STOP.replace('false', 'true'),
                      '{"hook_event_name": "Stop", "stop_hook_active": true}'):
            code, said = self.stop(d, again)
            self.assertEqual((code, self.runs(d)), (0, 0), said)

    def test_code_the_same_as_main_runs_nothing(self):
        d = self.project(1, self.FAILED, changed=False)
        code, said = self.stop(d)
        self.assertEqual((code, self.runs(d)), (0, 0), said)

    def test_a_new_file_counts_as_changed_code(self):
        d = self.project(1, self.FAILED, changed=False)
        write(os.path.join(d, 'new_tool.py'), 'y = 1\n')
        code, said = self.stop(d)
        self.assertEqual((code, self.runs(d)), (2, 1), said)

    def test_tests_that_cannot_be_set_up_do_not_hold_claude(self):
        d = self.project(3, 'Could not make .venv.\n')
        code, said = self.stop(d)
        self.assertEqual((code, self.runs(d)), (0, 1), said)


class TestHookSettings(unittest.TestCase):
    def test_each_hook_in_the_settings_names_a_script_that_is_there(self):
        with open(os.path.join(ROOT, '.claude', 'settings.json')) as fh:
            events = json.load(fh)['hooks']
        commands = ' '.join(h['command'] for entries in events.values()
                            for entry in entries for h in entry['hooks'])
        scripts = re.findall(r'"\$CLAUDE_PROJECT_DIR"/(\S+)', commands)
        self.assertTrue(scripts, commands)
        for script in scripts:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, script)),
                            script)
