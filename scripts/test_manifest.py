"""[INPUT]: Android and Windows release assets.
[OUTPUT]: Regression checks for the supported release platform set.
[POS]: Local and CI validation of the release manifest.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import tempfile
import unittest
from pathlib import Path

import manifest
from updates import AdaptationError, load_branding


class ReleasePlatformTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.dist = Path(temporary.name)
        self.brand = load_branding()
        for suffix in ("windows-amd64-setup.exe", "android-arm64-v8a.apk", "android-universal.apk"):
            (self.dist / f"{self.brand.package_name}-1.2.3-{suffix}").write_bytes(b"installer")

    def test_release_contains_android_and_windows(self):
        result = manifest.build_manifest(
            self.dist, "1.2.3", "123", "v1.2.3-beta", "beta", self.brand, ["测试发布平台"], [],
        )
        self.assertEqual(set(result["platforms"]), {"android", "windows"})
        self.assertEqual(len(result["platforms"]["android"]["files"]), 2)
        self.assertEqual(len(result["platforms"]["windows"]["files"]), 1)

    def test_stray_linux_installer_cannot_enter_a_new_release(self):
        (self.dist / f"{self.brand.package_name}-1.2.3-linux-amd64.deb").write_bytes(b"installer")
        with self.assertRaisesRegex(AdaptationError, "unrecognized"):
            manifest.collect_assets(self.dist, "1.2.3", "v1.2.3-beta", self.brand)


if __name__ == "__main__":
    unittest.main()
