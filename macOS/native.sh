#!/bin/sh
set -eu
INCLUDE="${NODE_INCLUDE:-$(dirname "$(node -p process.execPath)")/../include/node}"
xcrun clang -fobjc-arc -mmacosx-version-min=13.0 -Os -bundle -undefined dynamic_lookup -framework AppKit -framework UniformTypeIdentifiers -DNAPI_VERSION=8 -I"$INCLUDE" native.m -o app/drawings.node
