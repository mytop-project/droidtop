#!/usr/bin/env bash
# Puts Mozc's engine library (mytop-project/tracker#903 H7b's prerelease) into
# input-japanese/mozc/jniLibs/, where input-japanese/build.gradle.kts reads
# it. The release and the archive's SHA-256 are input-japanese/mozc-engine.pin;
# a mismatch fails the build rather than packaging something else. The
# archive's LICENSE-mozc, credits-mozc.html and MOZC_VERSION land beside the
# libraries (NOTICE.md's Mozc entries are taken from credits-mozc.html).
# The libraries come unstripped; AGP strips them when it packages the app
# (:app:strip*DebugSymbols, with the NDK the android-setup action installs).
# The dictionary, mozc.data, is not here: the keyboard downloads it the first
# time Japanese is used (MozcData in :input-japanese).
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
source "$ROOT/build-scripts/pinned-native-artifact.sh"
PIN="$ROOT/input-japanese/mozc-engine.pin"
DEST="$ROOT/input-japanese/mozc"
tag=$(sed -n 's/^tag=//p' "$PIN")
sha=$(sed -n 's/^sha256=//p' "$PIN")
: "${tag:?no tag in $PIN}" "${sha:?no sha256 in $PIN}"
if pinned_artifact_is_current "$DEST" "$tag" "$sha"; then
    echo "Mozc engine $tag already in place"
    exit 0
fi
work=$(mktemp -d)
trap 'rm -rf -- "${work:?}"' EXIT
download_native_archive "https://github.com/mytop-project/droidtop/releases/download/$tag/mozc-engine.tar.zst" \
    "$work/m.tar.zst" "$sha"
extract_native_archive "$work/m.tar.zst" "$DEST"
require_keyboard_engine_libs "$DEST" "libmozc.so" "$tag"
record_pinned_artifact "$DEST" "$tag" "$sha" 3
