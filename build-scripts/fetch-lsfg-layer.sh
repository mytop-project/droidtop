#!/usr/bin/env bash
# Puts the lsfg-vk layer (lsfg-vk-layer.yml) into runtime-windows/lsfg/jniLibs/,
# where runtime-windows/build.gradle.kts reads it. The release and the
# archive's SHA-256 are runtime-windows/lsfg-layer.pin; a mismatch fails the
# build rather than packaging something else.
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
source "$ROOT/build-scripts/pinned-native-artifact.sh"
PIN="$ROOT/runtime-windows/lsfg-layer.pin"
DEST="$ROOT/runtime-windows/lsfg"
tag=$(sed -n 's/^tag=//p' "$PIN")
sha=$(sed -n 's/^sha256=//p' "$PIN")
: "${tag:?no tag in $PIN}" "${sha:?no sha256 in $PIN}"
if pinned_artifact_is_current "$DEST" "$tag" "$sha"; then
    echo "lsfg layer $tag already in place"
    exit 0
fi
work=$(mktemp -d)
trap 'rm -rf -- "${work:?}"' EXIT
download_native_archive "https://github.com/mytop-project/droidtop/releases/download/$tag/lsfg-vk-layer.tar.zst" \
    "$work/l.tar.zst" "$sha"
extract_native_archive "$work/l.tar.zst" "$DEST"
record_pinned_artifact "$DEST" "$tag" "$sha" 3
