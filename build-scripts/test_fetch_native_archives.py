"""Exercise the pinned native archive fetch scripts with local tar fixtures."""

import hashlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parent
ABIS = ("arm64-v8a", "x86_64")
ARTIFACTS = (
    ("mozc-engine", "input-japanese/mozc", "libmozc.so", "Mozc engine"),
    ("rime-engine", "input-chinese/rime", "librime.so", "RIME engine"),
    ("lsfg-layer", "runtime-windows/lsfg", "liblsfg-vk-layer.so", "lsfg layer"),
)


class ArchiveFixture:
    def __init__(self, root, artifact):
        self.root = Path(root)
        self.name, dest, self.library, self.label = artifact
        self.dest = self.root / dest
        self.pin = self.dest.parent / f"{self.name}.pin"
        self.pin.parent.mkdir(parents=True)
        self.archive = self.root / "fixture.tar"

        scripts = self.root / "build-scripts"
        scripts.mkdir()
        script = scripts / f"fetch-{self.name}.sh"
        shutil.copy2(SCRIPTS / script.name, script)
        helper = SCRIPTS / "pinned-native-artifact.sh"
        # The same fixtures also run against the original standalone scripts.
        if helper.is_file():
            shutil.copy2(helper, scripts)
        self.command = ["bash", str(script)]

        # Replace transport and decompression only. tar and sha256sum run normally.
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        shims = {
            "curl": 'while [ "$1" != -o ]; do shift; done\ncp "$FIXTURE_ARCHIVE" "$2"\n',
            "zstd": 'cat "$2"\n',
        }
        for name, body in shims.items():
            shim = bin_dir / name
            shim.write_text("#!/bin/sh\nset -eu\n" + body)
            shim.chmod(0o755)
        self.env = dict(
            os.environ,
            PATH=f"{bin_dir}:{os.environ['PATH']}",
            FIXTURE_ARCHIVE=str(self.archive),
            LC_ALL="C",
        )

    def write_archive(self, abis=ABIS, payload="first", truncate=False, include_header=True):
        paths = [f"jniLibs/{abi}/{self.library}" for abi in abis]
        if self.name == "rime-engine" and include_header:
            paths.append("include/rime_api.h")
        with tarfile.open(self.archive, "w") as tar:
            for path in paths:
                contents = f"{payload} {path}".encode()
                entry = tarfile.TarInfo(path)
                entry.size = len(contents)
                tar.addfile(entry, io.BytesIO(contents))
        if truncate:
            # Keep the first member and cut the second member's data short.
            with self.archive.open("r+b") as archive:
                archive.truncate(1537)

    def write_pin(self, tag, sha=None):
        if sha is None:
            sha = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        stamp = f"{tag} {sha}\n"
        self.pin.write_text(f"tag={tag}\nsha256={sha}\n")
        return stamp.encode()

    def run(self, *, check=False):
        return subprocess.run(self.command, env=self.env, capture_output=True, text=True, check=check)

    def installed_files(self):
        return {
            path.relative_to(self.dest).as_posix(): path.read_bytes()
            for path in self.dest.rglob("*")
            if path.is_file()
        }


class FetchNativeArchives(unittest.TestCase):
    def test_install_cache_and_reproducible_rebuild(self):
        for artifact in ARTIFACTS:
            with self.subTest(artifact=artifact[0]), tempfile.TemporaryDirectory() as root:
                fixture = ArchiveFixture(root, artifact)
                fixture.write_archive()
                stamp = fixture.write_pin("fixture")
                fixture.run(check=True)
                installed = fixture.installed_files()
                self.assertEqual(installed[".pin"], stamp)
                for abi in ABIS:
                    path = f"jniLibs/{abi}/{fixture.library}"
                    self.assertEqual(installed[path], f"first {path}".encode())

                fixture.archive.unlink()
                repeat = fixture.run(check=True)
                self.assertEqual(repeat.stdout, f"{fixture.label} fixture already in place\n")
                self.assertEqual(fixture.installed_files(), installed)

                fixture.write_archive()
                self.assertEqual(fixture.write_pin("fixture"), stamp)
                (fixture.dest / ".pin").unlink()
                (fixture.dest / "stale").touch()
                fixture.run(check=True)
                self.assertEqual(fixture.installed_files(), installed)

                fixture.write_archive(payload="replacement")
                new_stamp = fixture.write_pin("fixture-next")
                fixture.run(check=True)
                rebuilt = fixture.installed_files()
                self.assertEqual(rebuilt[".pin"], new_stamp)
                for abi in ABIS:
                    path = f"jniLibs/{abi}/{fixture.library}"
                    self.assertEqual(rebuilt[path], f"replacement {path}".encode())

    def test_bad_checksum_leaves_previous_install_untouched(self):
        for artifact in ARTIFACTS:
            with self.subTest(artifact=artifact[0]), tempfile.TemporaryDirectory() as root:
                fixture = ArchiveFixture(root, artifact)
                fixture.write_archive()
                fixture.write_pin("fixture")
                fixture.run(check=True)
                installed = fixture.installed_files()

                fixture.write_archive(payload="replacement")
                fixture.write_pin("fixture-next", sha="0" * 64)
                result = fixture.run()
                self.assertEqual(result.returncode, 1)
                self.assertIn("FAILED", result.stdout)
                self.assertEqual(fixture.installed_files(), installed)

    def test_partial_extraction_does_not_mark_install_complete_and_can_retry(self):
        for artifact in ARTIFACTS:
            with self.subTest(artifact=artifact[0]), tempfile.TemporaryDirectory() as root:
                fixture = ArchiveFixture(root, artifact)
                fixture.write_archive(truncate=True)
                fixture.write_pin("fixture")
                result = fixture.run()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Unexpected EOF", result.stderr)
                self.assertIn(f"jniLibs/{ABIS[0]}/{fixture.library}", fixture.installed_files())
                self.assertFalse((fixture.dest / ".pin").exists())

                fixture.write_archive()
                stamp = fixture.write_pin("fixture")
                fixture.run(check=True)
                self.assertEqual(fixture.installed_files()[".pin"], stamp)

    def test_missing_abi_fails_without_marking_install_complete(self):
        for artifact in ARTIFACTS[:2]:
            for present, missing in (ABIS, ABIS[::-1]):
                with self.subTest(artifact=artifact[0], missing=missing), tempfile.TemporaryDirectory() as root:
                    fixture = ArchiveFixture(root, artifact)
                    fixture.write_archive(abis=(present,))
                    fixture.write_pin("fixture")
                    result = fixture.run()
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stderr, "")
                    self.assertEqual(
                        result.stdout.splitlines()[-1],
                        f"no jniLibs/{missing}/{fixture.library} in fixture",
                    )
                    self.assertFalse((fixture.dest / ".pin").exists())

    def test_rime_requires_its_header(self):
        with tempfile.TemporaryDirectory() as root:
            fixture = ArchiveFixture(root, ARTIFACTS[1])
            fixture.write_archive(include_header=False)
            fixture.write_pin("fixture")
            result = fixture.run()
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout.splitlines()[-1], "no include/rime_api.h in fixture")
            self.assertFalse((fixture.dest / ".pin").exists())
