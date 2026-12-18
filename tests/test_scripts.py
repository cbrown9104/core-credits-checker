"""Tests for the helper scripts: scripts/test-all.sh (the one command that
runs every test) and the Claude Code hooks in .claude/hooks.

Each script is run for real and judged by its exit code and by what it
prints. The projects they run against are made up, in a temporary folder.

Run:  python -m unittest discover -s tests -v
"""
import os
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
