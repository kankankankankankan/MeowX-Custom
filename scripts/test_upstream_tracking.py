"""[INPUT]: Identity, updater and preparation version checks.
[OUTPUT]: Regression checks for releases newer than the reviewed baseline.
[POS]: Runs in the overlay preflight before platform compilation.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import identity
import plan
import prepare
import updates


class StopPreparation(Exception):
    pass


class UpstreamTagTests(unittest.TestCase):
    def test_selects_newest_numeric_tag_without_a_release(self):
        refs = '\n'.join(f'{"a" * 40}\trefs/tags/{tag}' for tag in [
            'v0.6.7', 'v0.6.8', 'v0.6.10', 'v0.6.9', 'v0.7.0-beta', 'nightly', 'v1.0.0-rc1',
        ])
        with patch.object(plan, 'command', return_value=refs) as remote, patch.object(plan, 'api') as api:
            self.assertEqual(plan.latest_upstream_tag(), 'v0.6.10')
        remote.assert_called_once_with('git', 'ls-remote', '--tags', '--refs',
                                       'https://github.com/mmwx-group/meowC.git')
        api.assert_not_called()

    def test_accepts_numeric_tags_without_v_prefix(self):
        with patch.object(plan, 'command', return_value=f'{"a" * 40}\trefs/tags/1.2.3'):
            self.assertEqual(plan.latest_upstream_tag(), '1.2.3')

    def test_fails_clearly_without_version_tags(self):
        with patch.object(plan, 'command', return_value=f'{"a" * 40}\trefs/tags/nightly'):
            with self.assertRaisesRegex(ValueError, 'No upstream version tags'):
                plan.latest_upstream_tag()


class UpstreamTrackingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.commands = []
        baseline = updates.EXPECTED_UPSTREAM_VERSION.split(".")
        baseline[-1] = str(int(baseline[-1]) + 1)
        self.version = ".".join(baseline)
        (self.source / "pubspec.yaml").write_text(f"version: {self.version}+1\n")

    def test_identity_accepts_resolved_version_and_rejects_stale_baseline(self):
        with patch.object(identity, "build_text_plan", return_value=identity.TextPlan(self.source)) as plan:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(identity.main(["identity.py", str(self.source)]), 1)
                plan.assert_not_called()
                self.assertEqual(identity.main([
                    "identity.py", str(self.source), "--source-version", self.version,
                ]), 0)
                self.assertEqual(identity.main([
                    "identity.py", str(self.source), "--source-version", "invalid",
                ]), 1)
            plan.assert_called_once()

    def test_updater_accepts_resolved_version_and_rejects_mismatches(self):
        with self.assertRaises(updates.AdaptationError):
            updates._check_source(self.source)
        updates._check_source(self.source, self.version)
        with self.assertRaises(updates.AdaptationError):
            updates._check_source(self.source, "9.9.9")
        with self.assertRaises(updates.AdaptationError):
            updates._check_source(self.source, "invalid")

    def prepare_until_updater(self, ref):
        build = {"sha": "a" * 40, "ref": ref, "channel": "beta"}
        (self.root / "build.json").write_text(json.dumps(build))
        (self.root / "upstream.lock").write_text(json.dumps({"contracts": {}, "wintun": {}}))
        def run(*args):
            self.commands.append(args)
            if "scripts/updates.py" in args:
                raise StopPreparation()

        previous = Path.cwd()
        os.chdir(self.root)
        try:
            with patch.object(sys, "argv", ["prepare.py", str(self.source)]), \
                 patch.object(prepare.subprocess, "check_output", side_effect=["a" * 40, "b" * 40]), \
                 patch.object(prepare, "run", side_effect=run):
                prepare.main()
        finally:
            os.chdir(previous)
    def test_prepare_passes_actual_version_to_both_adapters(self):
        with self.assertRaises(StopPreparation):
            self.prepare_until_updater("v" + self.version)
        for script in ("scripts/identity.py", "scripts/updates.py"):
            commands = [args for args in self.commands if script in args]
            self.assertEqual(len(commands), 1)
            self.assertEqual(commands[0][-2:], ("--source-version", self.version))

    def test_prepare_accepts_full_commit_with_its_source_version(self):
        with self.assertRaises(StopPreparation):
            self.prepare_until_updater("a" * 40)
        self.assertEqual(self.commands[-1][-2:], ("--source-version", self.version))

    def test_prepare_rejects_tag_and_source_version_mismatch(self):
        with self.assertRaisesRegex(ValueError, "tag and source version differ"):
            self.prepare_until_updater("v9.9.9")


if __name__ == "__main__":
    unittest.main()
