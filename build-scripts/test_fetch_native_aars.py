"""Offline entry-point tests for native AARs installed into Maven repositories."""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET


SCRIPTS = Path(__file__).resolve().parent
ARTIFACTS = (
    ("fetch-aria2-engine.sh", "net-core/aria2-engine.pin", "net-core/aria2-engine",
     "io.github.bi0shacker001", "aria2-engine", "SHA256SUMS"),
    ("fetch-windowcast-lib.sh", "app/windowcast.pin", "app/windowcast-lib",
     "dev.windowcast", "windowcast-android", "SHA256SUMS-android-library"),
)


class FetchNativeAarsTest(unittest.TestCase):
    def prepare(self, artifact):
        script, pin, dest, self.group, self.name, self.manifest = artifact
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        scripts = self.root / "build-scripts"
        scripts.mkdir()
        self.script = scripts / script
        shutil.copy2(SCRIPTS / script, self.script)
        helper = SCRIPTS / "pinned-native-artifact.sh"
        if helper.exists():
            shutil.copy2(helper, scripts)
        self.pin = self.root / pin
        self.pin.parent.mkdir()
        self.dest = self.root / dest
        self.release = self.root / "releases"
        self.release.mkdir()
        self.log = self.root / "curl.log"
        self.log.touch()
        tools = self.root / "bin"
        tools.mkdir()
        curl = tools / "curl"
        curl.write_text(
            "#!/usr/bin/env bash\n"
            "set -eu\n"
            'printf "%s\\n" "${@: -1}" >> "$TEST_CURL_LOG"\n'
            'url=${@: -1}\n'
            'cp "$TEST_RELEASES/${url##*/download/}" "${@: -2:1}"\n'
        )
        curl.chmod(0o755)
        scratch = self.root / "scratch"
        scratch.mkdir()
        self.env = dict(
            os.environ,
            PATH=f"{tools}{os.pathsep}{os.environ['PATH']}",
            TEST_RELEASES=str(self.release),
            TEST_CURL_LOG=str(self.log),
            TMPDIR=str(scratch),
            LC_ALL="C",
        )

    def publish_fixture(self, version, *, tag=None, bad_download=False, manifest_entry="match"):
        tag = tag or f"v{version}"
        payload = f"fixture AAR for {version}\n".encode()
        sha = hashlib.sha256(payload).hexdigest()
        filename = f"{self.name}-{version}.aar"
        release = self.release / tag
        release.mkdir()
        (release / filename).write_bytes(b"unexpected download" if bad_download else payload)
        listed_hash = "0" * 64 if manifest_entry == "wrong" else sha
        listed_name = "other.aar" if manifest_entry == "missing" else filename
        (release / self.manifest).write_text(f"{listed_hash}  {listed_name}\n")
        self.pin.write_text(f"tag={tag}\nsha256={sha}\n")
        return payload, f"{tag} {sha}\n"

    def fetch(self):
        return subprocess.run(
            ["bash", str(self.script)], cwd=self.root, env=self.env,
            capture_output=True, text=True, check=False,
        )

    def check_maven_output(self, version, payload):
        repo = self.dest / "repo"
        directory = repo.joinpath(*self.group.split("."), self.name, version)
        stem = f"{self.name}-{version}"
        self.assertEqual({p.name for p in directory.iterdir()}, {f"{stem}.aar", f"{stem}.pom"})
        self.assertEqual((directory / f"{stem}.aar").read_bytes(), payload)
        pom = (directory / f"{stem}.pom").read_bytes()
        project = ET.fromstring(pom)
        namespace = {"m": "http://maven.apache.org/POM/4.0.0"}
        self.assertEqual(project.tag, "{http://maven.apache.org/POM/4.0.0}project")
        self.assertEqual(
            {child.tag.rsplit("}", 1)[-1]: child.text for child in project},
            {"modelVersion": "4.0.0", "groupId": self.group, "artifactId": self.name,
             "version": version, "packaging": "aar"},
        )
        self.assertIsNone(project.find("m:dependencies", namespace))
        return pom

    def test_installs_and_caches_pinned_version(self):
        for artifact in ARTIFACTS:
            with self.subTest(script=artifact[0]):
                self.prepare(artifact)
                payload, marker = self.publish_fixture("1.2.3")
                result = self.fetch()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((self.dest / ".pin").read_text(), marker)
                self.check_maven_output("1.2.3", payload)
                self.assertEqual(len(self.log.read_text().splitlines()), 2)

                result = self.fetch()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("v1.2.3 already in place", result.stdout)
                self.assertEqual(len(self.log.read_text().splitlines()), 2)

    def test_windowcast_repairs_an_incomplete_or_corrupted_cache(self):
        for damage in ("empty_pom", "missing_aar", "wrong_aar"):
            with self.subTest(damage=damage):
                self.prepare(ARTIFACTS[1])
                version = "1.2.3"
                payload, marker = self.publish_fixture(version)
                result = self.fetch()
                self.assertEqual(result.returncode, 0, result.stderr)
                directory = self.dest / "repo/dev/windowcast/windowcast-android" / version
                aar = directory / f"windowcast-android-{version}.aar"
                if damage == "empty_pom":
                    aar.with_suffix(".pom").write_bytes(b"")
                elif damage == "missing_aar":
                    aar.unlink()
                else:
                    aar.write_bytes(b"corrupted cached AAR")
                self.assertEqual((self.dest / ".pin").read_text(), marker)

                result = self.fetch()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(len(self.log.read_text().splitlines()), 4)
                self.check_maven_output(version, payload)
                self.assertEqual((self.dest / ".pin").read_text(), marker)

    def test_new_version_coexists_and_reinstall_reproduces_outputs(self):
        for artifact in ARTIFACTS:
            with self.subTest(script=artifact[0]):
                self.prepare(artifact)
                old, _ = self.publish_fixture("1.2.3")
                result = self.fetch()
                self.assertEqual(result.returncode, 0, result.stderr)
                first_pom = self.check_maven_output("1.2.3", old)

                new, marker = self.publish_fixture("2.0.0", tag="2.0.0")
                result = self.fetch()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.check_maven_output("1.2.3", old), first_pom)
                new_pom = self.check_maven_output("2.0.0", new)
                self.assertEqual((self.dest / ".pin").read_text(), marker)

                shutil.rmtree(self.dest)
                result = self.fetch()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.check_maven_output("2.0.0", new), new_pom)
                self.assertEqual((self.dest / ".pin").read_text(), marker)

    def test_rejects_archive_that_does_not_match_pin(self):
        for artifact in ARTIFACTS:
            with self.subTest(script=artifact[0]):
                self.prepare(artifact)
                self.publish_fixture("1.2.3", bad_download=True)
                result = self.fetch()
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"{self.name}-1.2.3.aar: FAILED", result.stdout)
                self.assertFalse(self.dest.exists())

    def test_rejects_release_manifest_without_matching_digest(self):
        for artifact in ARTIFACTS:
            for entry in ("wrong", "missing"):
                with self.subTest(script=artifact[0], entry=entry):
                    self.prepare(artifact)
                    self.publish_fixture("1.2.3", manifest_entry=entry)
                    result = self.fetch()
                    self.assertEqual(result.returncode, 1)
                    listed_hash = "0" * 64 if entry == "wrong" else ""
                    self.assertIn(f"the release's {self.manifest} lists '{listed_hash}'", result.stderr)
                    self.assertFalse(self.dest.exists())


if __name__ == "__main__":
    unittest.main()
