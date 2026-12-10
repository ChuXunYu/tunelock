#!/usr/bin/env bash
# Sync staged GitHub Actions workflow files from ci/*.yml into .github/workflows/,
# push to remote, watch the triggered run, and auto-extract failed logs on failure.

set -euo pipefail

BRANCH="${1:-main}"
TAG="${2:-}"
STAGE_DIR="ci"

echo "[1/4] Pulling latest remote commits with rebase..."
git pull --rebase origin "$BRANCH"

shopt -s nullglob
STAGED_FILES=("${STAGE_DIR}"/*.yml "${STAGE_DIR}"/*.yaml)
shopt -u nullglob

if [ "${#STAGED_FILES[@]}" -gt 0 ]; then
    echo "[2/4] Syncing ${#STAGED_FILES[@]} workflow file(s) into .github/workflows/..."
    mkdir -p .github/workflows
    NAMES=()
    for src in "${STAGED_FILES[@]}"; do
        base="$(basename "$src")"
        git mv -f "$src" ".github/workflows/${base}"
        NAMES+=("$base")
    done
    git commit -m "ci: sync workflow(s) (${NAMES[*]})"
else
    echo "[2/4] No staged workflow files found in ${STAGE_DIR}/. Skipping move."
fi

echo "[3/4] Pushing branch ${BRANCH}..."
git push origin "$BRANCH"

if [ -n "$TAG" ]; then
    echo "Creating and pushing tag ${TAG}..."
    git tag "$TAG"
    git push origin "$TAG"
fi

if ! command -v gh >/dev/null 2>&1; then
    echo "gh CLI not found; skipping workflow watch."
    exit 0
fi

echo "[4/4] Waiting for latest GitHub Actions run..."
sleep 3

RUN_ID="$(gh run list --limit 1 --json databaseId -q '.[0].databaseId' || true)"
if [ -z "$RUN_ID" ]; then
    echo "No workflow run found yet. Run 'gh run watch' manually."
    exit 0
fi

if ! gh run watch "$RUN_ID" --exit-status; then
    echo ""
    echo "Workflow run ${RUN_ID} failed. Extracting failed step logs..."
    gh run view "$RUN_ID" --log-failed
    exit 1
fi

echo "Workflow run ${RUN_ID} passed!"
