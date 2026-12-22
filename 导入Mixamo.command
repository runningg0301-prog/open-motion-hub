#!/bin/zsh
cd "$(dirname "$0")" || exit 1
export BLENDER_USER_RESOURCES="$PWD/Private/BlenderProfile"
mkdir -p "$BLENDER_USER_RESOURCES"
"/Applications/Blender.app/Contents/MacOS/Blender" -b --factory-startup --disable-autoexec --python-exit-code 1 -P tools/import_mixamo.py -- "$@"
