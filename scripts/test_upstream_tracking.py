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


class UpstreamReleaseTests(unittest.TestCase):
    def test_release_metadata_reads_release_body_before_legacy_asset(self):
        body = '<!-- build-metadata={"ref":"v0.7.0","sha":"a"} -->'
        with patch.object(plan, 'command', return_value=body) as command:
            metadata = plan.release_metadata('v1.0.54-beta', 'owner/repo')
        self.assertEqual(metadata['ref'], 'v0.7.0')
        command.assert_called_once_with(
            'gh', 'release', 'view', 'v1.0.54-beta', '--repo', 'owner/repo',
            '--json', 'body', '--jq', '.body',
        )

    def test_selects_highest_published_stable_release(self):
        releases = [
            {'tag_name': 'v0.6.9', 'draft': False, 'prerelease': False},
            {'tag_name': 'v0.6.10', 'draft': False, 'prerelease': False},
            {'tag_name': 'v0.6.11', 'draft': True, 'prerelease': False},
            {'tag_name': 'v0.7.0', 'draft': False, 'prerelease': True},
            {'tag_name': 'v1.0.0-rc1', 'draft': False, 'prerelease': False},
        ]
        with patch.object(plan, 'api', return_value=releases) as api:
            self.assertEqual(plan.latest_upstream_release(), 'v0.6.10')
        api.assert_called_once_with('repos/mmwx-group/meowC/releases?per_page=100')

    def test_accepts_release_without_v_prefix(self):
        releases = [{'tag_name': '1.2.3', 'draft': False, 'prerelease': False}]
        with patch.object(plan, 'api', return_value=releases):
            self.assertEqual(plan.latest_upstream_release(), '1.2.3')

    def test_fails_clearly_without_published_stable_releases(self):
        with patch.object(plan, 'api', return_value=[]):
            with self.assertRaisesRegex(ValueError, 'No published stable upstream releases'):
                plan.latest_upstream_release()

    def test_automatic_selection_waits_instead_of_publishing_older_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'config').mkdir()
            (root / 'config/branding.json').write_text(json.dumps({
                'channel': 'beta', 'repository': 'https://github.com/owner/repo',
            }))
            (root / 'upstream.lock').write_text(json.dumps({'tag': 'v0.6.7', 'sha': 'a' * 40}))
            previous = {'ref': 'v0.6.8', 'sha': 'b' * 40, 'channel': 'beta',
                        'fingerprint': 'old', 'recipe': 'c' * 40}

            def command(*args):
                if args[:3] == ('git', 'ls-tree', 'HEAD'):
                    return 'tree'
                if args[:3] == ('git', 'rev-parse', 'HEAD'):
                    return 'd' * 40
                if args[:3] == ('gh', 'release', 'list'):
                    return json.dumps([{'tagName': 'v1.0.46-beta', 'isDraft': False, 'isPrerelease': True}])
                if args[:3] == ('gh', 'release', 'download') and 'build.json' in args:
                    return json.dumps(previous)
                if args[:3] == ('gh', 'release', 'view'):
                    return ''
                self.fail(f'Unexpected command {args}')

            old_cwd = Path.cwd()
            os.chdir(root)
            try:
                with patch.dict(os.environ, {'UPSTREAM_REF': '', 'CHANNEL': 'beta', 'FORCE': 'true',
                                             'GITHUB_REPOSITORY': 'owner/repo', 'GITHUB_RUN_NUMBER': '47',
                                             'GITHUB_STEP_SUMMARY': str(root / 'summary.md'),
                                             'GITHUB_OUTPUT': str(root / 'outputs')}), \
                     patch.object(plan, 'latest_upstream_release', return_value='v0.6.7'), \
                     patch.object(plan, 'api', return_value={'sha': 'a' * 40}), \
                     patch.object(plan, 'command', side_effect=command), \
                     contextlib.redirect_stdout(io.StringIO()):
                    plan.main()
            finally:
                os.chdir(old_cwd)
            self.assertEqual(json.loads((root / 'build.json').read_text())['required'], 'false')
            self.assertIn('等待上游正式 Release', (root / 'summary.md').read_text())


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

    def test_contracts_exclude_unused_upstream_workflows(self):
        lock_path = Path(__file__).resolve().parents[1] / "upstream.lock"
        lock = json.loads(lock_path.read_text())
        workflow_contracts = [
            name for name in lock["contracts"] if name.startswith(".github/workflows/")
        ]
        self.assertEqual(workflow_contracts, [])


if __name__ == "__main__":
    unittest.main()
