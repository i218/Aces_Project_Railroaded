import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile

script = Path(__file__).resolve().parents[1] / "tools/github_release.py"
spec = importlib.util.spec_from_file_location("github_release", script)
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class ReleaseTests(unittest.TestCase):
    def test_unexpected_path_is_rejected_even_with_runtime_extension(self):
        for path in ("private.bundle", release.MEDIA + "lua/shared/backup.lua",
                     release.MEDIA + "textures/Body/workbench.png"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "unexpected"):
                release.audit_paths(release.TRACKED | {path})

    def test_private_markers_are_rejected(self):
        for value in (b"author" + b"@" + b"example.invalid",
                      ("C:" + "/" + "Users" + "/" + "example/mesh").encode("utf-16le"),
                      ("/" + "home" + "/example/mesh").encode()):
            with self.subTest(), self.assertRaisesRegex(ValueError, "Private metadata"):
                release.scan("fixture", value)

    def test_png_exif_is_rejected(self):
        header = b"\x89PNG\r\n\x1a\n"
        exif = b"\0\0\0\0eXIf\0\0\0\0"
        with self.assertRaisesRegex(ValueError, "PNG metadata"):
            release.audit_png("fixture.png", header + exif)

    def test_real_packages_and_untracked_work_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            (output / "work-file.blend").write_bytes(b"test")
            head, files = release.snapshot("HEAD")
            _, (runtime, sources, _, _) = release.package(head, files, output)
            with zipfile.ZipFile(runtime) as archive:
                self.assertEqual(set(archive.namelist()), release.RUNTIME)
                self.assertNotIn("src/java/aces/railroaded/AircraftRailCargo.java", archive.namelist())
            with zipfile.ZipFile(sources) as archive:
                self.assertEqual(set(archive.namelist()), release.SOURCE)
                self.assertFalse(any(name.endswith(".jar") for name in archive.namelist()))
