#!/usr/bin/env bash
# Puts windowcast's Android library (docs/SPEC.md 7a, "Remote streaming is windowcast's library") into
# app/windowcast-lib/repo/, laid out as a Maven repository that settings.gradle.kts reads, so :app depends on it
# as dev.windowcast:windowcast-android:<version> like any library. The AAR (client-core for arm64-v8a and
# x86_64, the session, decoder, input and sign-in types) is built and attached to each windowcast release by
# mytop-project/windowcast's "Viewer release" workflow; the release tag and the AAR's SHA-256 are app/windowcast.pin.
# The release's own SHA256SUMS-android-library must agree with the pin, and a mismatch in either fails the
# build rather than packaging something else.
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
source "$ROOT/build-scripts/pinned-native-artifact.sh"
PIN="$ROOT/app/windowcast.pin"
DEST="$ROOT/app/windowcast-lib"
tag=$(sed -n 's/^tag=//p' "$PIN")
sha=$(sed -n 's/^sha256=//p' "$PIN")
: "${tag:?no tag in $PIN}" "${sha:?no sha256 in $PIN}"
version=${tag#v}
aar="windowcast-android-$version.aar"
pom="windowcast-android-$version.pom"
dir="$DEST/repo/dev/windowcast/windowcast-android/$version"
if pinned_artifact_is_current "$DEST" "$tag" "$sha" \
    && [ -s "$dir/$pom" ] && [ -f "$dir/$aar" ] \
    && printf '%s  %s\n' "$sha" "$dir/$aar" | sha256sum -c --status; then
    echo "windowcast library $tag already in place"
    exit 0
fi
base="https://github.com/mytop-project/windowcast/releases/download/$tag"
work=$(mktemp -d)
trap 'rm -rf -- "${work:?}"' EXIT
manifest="$work/SHA256SUMS-android-library"
download_native_artifact "$base/$aar" "$work/$aar"
download_native_artifact "$base/SHA256SUMS-android-library" "$manifest"
verify_aar_release_checksums "$work/$aar" "$manifest" "$sha"
# The AAR has no dependencies of its own beyond the Kotlin standard library, which droidtop already has.
stage_maven_aar "$DEST" "$work/$aar" "dev.windowcast" "windowcast-android" "$version"
record_pinned_artifact "$DEST" "$tag" "$sha" 8
