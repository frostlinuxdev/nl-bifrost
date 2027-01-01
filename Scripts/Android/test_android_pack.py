"""The Android pack's cut-down modules."""

from pathlib import Path
import io
import shutil
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Tools/Android"))

import android_framework  # noqa: E402
import android_pack  # noqa: E402


@unittest.skipUnless(shutil.which("debugfs") and shutil.which("mke2fs"), "needs debugfs and mke2fs")
class TrimTests(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.work = Path(holder.name)

    def module(self, name, compressed):
        """A module like the image's, in the /system/apex of a folder that becomes the pack."""
        tree = self.work / f"{name}-tree"
        for path, data in {"javalib/framework-x.jar": b"jar", "lib64/libx.so": b"library", "bin/ethtool": b"GPL program",
                           "etc/fs/microdroid_kernel": b"GPL kernel", "apex_manifest.pb": b"manifest"}.items():
            (tree / path).parent.mkdir(parents=True, exist_ok=True)
            (tree / path).write_bytes(data)
        payload = self.work / f"{name}-payload.img"
        android_pack.make_filesystem(tree, payload)
        inner = io.BytesIO()
        with zipfile.ZipFile(inner, "w") as package:
            package.write(payload, "apex_payload.img")
            package.writestr("assets/NOTICE.html.gz", b"notice")
            package.writestr("META-INF/CERT.RSA", b"signature of the whole module")
        folder = self.work / "root/system/apex"
        folder.mkdir(parents=True, exist_ok=True)
        if compressed:
            with zipfile.ZipFile(folder / f"{name}.capex", "w") as package:
                package.writestr("original_apex", inner.getvalue())
        else:
            (folder / f"{name}.apex").write_bytes(inner.getvalue())
        return folder

    def test_gpl_programs_go_and_what_setup_takes_stays(self):
        for name, compressed in (("com.android.tethering", True), ("com.android.virt", False)):
            with self.subTest(name):
                folder = self.module(name, compressed)
                android_pack.trim_module(folder, name, self.work)
                self.assertEqual([path.name for path in folder.glob(f"{name}.*")], [f"{name}.apex"])
                with zipfile.ZipFile(folder / f"{name}.apex") as package:
                    self.assertEqual(package.read("assets/NOTICE.html.gz"), b"notice")
                    self.assertNotIn("META-INF/CERT.RSA", package.namelist())
                    payload = package.read("apex_payload.img")
                    self.assertIn(b"javalib", package.read("assets/CHANGES.txt"))
                self.assertNotIn(b"GPL", payload)
                # Setup reads it from the pack as it reads the original.
                system = self.work / f"{name}-system.img"
                android_pack.make_filesystem(self.work / "root", system)
                target = self.work / f"{name}-installed"
                work = self.work / f"{name}-work"
                work.mkdir()
                android_framework.extract_mainline(system, name.removeprefix("com.android."), work, target)
                installed = target / "apex" / name
                self.assertEqual((installed / "javalib/framework-x.jar").read_bytes(), b"jar")
                self.assertEqual((installed / "lib64/libx.so").read_bytes(), b"library")

    def test_the_same_module_gives_the_same_bytes(self):
        results = []
        for _ in range(2):
            folder = self.module("com.android.virt", False)
            android_pack.trim_module(folder, "com.android.virt", self.work)
            results.append((folder / "com.android.virt.apex").read_bytes())
        self.assertEqual(*results)


if __name__ == "__main__":
    unittest.main()
