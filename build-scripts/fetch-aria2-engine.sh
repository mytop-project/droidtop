#!/usr/bin/env bash
# Puts the aria2 download engine's Android library (docs/SPEC.md 12a "One download
# engine") into net-core/aria2-engine/repo/, laid out as a Maven repository that
# settings.gradle.kts reads, so :net-core depends on it as
# io.github.bi0shacker001:aria2-engine:<version> like any library. The AAR (libaria2 for
# arm64-v8a and x86_64, the engine service, its broker and the Kotlin API) is built and
# released by bi0shacker001/aria2-engine; the release tag and the AAR's SHA-256 are
# net-core/aria2-engine.pin. The release's own SHA256SUMS must agree with the pin, and a
# mismatch in either fails the build rather than packaging something else.
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
source "$ROOT/build-scripts/pinned-native-artifact.sh"
PIN="$ROOT/net-core/aria2-engine.pin"
DEST="$ROOT/net-core/aria2-engine"
tag=$(sed -n 's/^tag=//p' "$PIN")
sha=$(sed -n 's/^sha256=//p' "$PIN")
: "${tag:?no tag in $PIN}" "${sha:?no sha256 in $PIN}"
version=${tag#v}
if pinned_artifact_is_current "$DEST" "$tag" "$sha"; then
    echo "aria2 engine $tag already in place"
    exit 0
fi
base="https://github.com/bi0shacker001/aria2-engine/releases/download/$tag"
work=$(mktemp -d)
aar="$work/aria2-engine-$version.aar"
manifest="$work/SHA256SUMS"
download_native_artifact "$base/${aar##*/}" "$aar"
download_native_artifact "$base/SHA256SUMS" "$manifest"
verify_aar_release_checksums "$aar" "$manifest" "$sha"
# The AAR's only dependency is kotlinx-coroutines, which droidtop already has.
stage_maven_aar "$DEST" "$aar" "io.github.bi0shacker001" "aria2-engine" "$version"
record_pinned_artifact "$DEST" "$tag" "$sha" 8
