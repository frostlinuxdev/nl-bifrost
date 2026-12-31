#!/usr/bin/env bash
# Run Tests/Unit/test_android_file_identity.c as an Android app, in a scratch root whose data folders have a device's modes.
set -eu
EMU=${BIFROST_EMU:-./bifrost-emu}
TEST=Tests/Unit/test_android_file_identity.elf
[ -f "$TEST" ] || { echo "$TEST is missing; build it with make setup-tests"; exit 1; }
ROOT=$(mktemp -d "${TMPDIR:-/tmp}/bifrost-identity-test.XXXXXX")
trap 'rm -rf "$ROOT"' EXIT
mkdir -p "$ROOT/data/data/app"
chmod 771 "$ROOT/data" "$ROOT/data/data"
chmod 700 "$ROOT/data/data/app"
cp "$TEST" "$ROOT/test.elf"
"$EMU" --android-runtime --android-app-id 10123 --rootfs "$ROOT" /test.elf
