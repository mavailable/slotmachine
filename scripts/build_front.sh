#!/usr/bin/env bash
# Build the React/TypeScript frontend and copy the static assets.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FRONT="$ROOT/third_party/slot_ui"

if [ ! -d "$FRONT" ]; then
    echo "Frontend source directory $FRONT not found"
    # Even without the React sources, a prebuilt static interface exists
    # under $ROOT/static in version control.  No further action is required.
    exit 0
fi

# Attempt to build the React frontend if npm and a package lock are present.
build_success=false
pushd "$FRONT" >/dev/null
if [ -f package.json ] && command -v npm >/dev/null 2>&1; then
    if [ -f package-lock.json ]; then
        echo "Running npm ci…"
        if npm ci && npm run build; then
            build_success=true
        else
            echo "npm build failed; falling back to prebuilt frontend"
        fi
    else
        echo "package-lock.json missing; cannot run 'npm ci'."
        echo "Skipping React build."
    fi
else
    echo "No package.json or npm unavailable in $FRONT; nothing to build"
fi
popd >/dev/null

if [ "$build_success" = true ] && [ -d "$FRONT/build" ]; then
    # When a build succeeds, replace the contents of the static directory
    # with the compiled assets.  Remove any existing files first.
    rm -rf "$ROOT/static"
    mkdir -p "$ROOT/static"
    cp -r "$FRONT/build/"* "$ROOT/static/"
    echo "Frontend built → static/"
else
    # When no build is possible, leave the existing static directory
    # untouched.  The version controlled `static/index.html` will be
    # served by FastAPI.  No cleanup is performed here to avoid
    # accidentally deleting the minimal interface.
    echo "Using prebuilt static interface"
fi