# Common staging for pinned native build inputs.

pinned_artifact_is_current() {
    local dest="$1" tag="$2" sha="$3"
    [ -f "$dest/.pin" ] && [ "$(cat "$dest/.pin")" = "$tag $sha" ]
}

download_native_artifact() {
    local url="$1" output="$2"
    curl -fsSL --retry 5 --retry-delay 10 -o "$output" "$url"
}

verify_pinned_sha256() {
    local artifact="$1" sha="$2"
    echo "$sha  $artifact" | sha256sum -c -
}

download_native_archive() {
    local url="$1" archive="$2" sha="$3"
    download_native_artifact "$url" "$archive"
    verify_pinned_sha256 "$archive" "$sha"
}

extract_native_archive() {
    local archive="$1" dest="$2"
    shift 2
    rm -rf -- "${dest:?}"
    mkdir -p "$dest"
    zstd -dc "$archive" | tar -C "$dest" "$@" -xf -
}

require_keyboard_engine_libs() {
    local dest="$1" library="$2" tag="$3" abi
    for abi in arm64-v8a x86_64; do
        if [ ! -f "$dest/jniLibs/$abi/$library" ]; then
            echo "no jniLibs/$abi/$library in $tag"
            return 1
        fi
    done
}

record_pinned_artifact() {
    local dest="$1" tag="$2" sha="$3" depth="$4"
    echo "$tag $sha" > "$dest/.pin"
    find "$dest" -maxdepth "$depth" -type f
}

verify_aar_release_checksums() {
    local aar="$1" manifest="$2" sha="$3" listed
    verify_pinned_sha256 "$aar" "$sha"
    listed=$(awk -v f="${aar##*/}" '$2 == f { print $1 }' "$manifest")
    if [ "$listed" != "$sha" ]; then
        echo "the release's ${manifest##*/} lists '$listed' for the AAR, the pin says $sha" >&2
        return 1
    fi
}

stage_maven_aar() {
    local dest="$1" aar="$2" group="$3" artifact="$4" version="$5" dir
    # Keep older versions. Gradle resolves the coordinate for the current pin.
    dir="$dest/repo/${group//.//}/$artifact/$version"
    mkdir -p "$dir"
    cp "$aar" "$dir/"
    cat > "$dir/$artifact-$version.pom" <<POM
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>$group</groupId>
  <artifactId>$artifact</artifactId>
  <version>$version</version>
  <packaging>aar</packaging>
</project>
POM
}
