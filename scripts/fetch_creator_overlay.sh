#!/usr/bin/env bash
# Render-only: merge PRIVATE creator overlay. No token → skip (public builds stay clean).
set -euo pipefail

TOKEN="${CREATOR_OVERLAY_TOKEN:-}"
REPO="${CREATOR_OVERLAY_REPO:-Axisspt/sparlio-desk}"
REF="${CREATOR_OVERLAY_REF:-main}"

if [[ -z "${TOKEN}" ]]; then
  echo "Creator overlay: skipped (CREATOR_OVERLAY_TOKEN unset)"
  exit 0
fi

TMP="$(mktemp -d)"
cleanup() { rm -rf "${TMP}"; }
trap cleanup EXIT

echo "Creator overlay: fetching ${REPO}@${REF}"
git clone --depth 1 --branch "${REF}" \
  "https://x-access-token:${TOKEN}@github.com/${REPO}.git" \
  "${TMP}/overlay"

ROOT="${TMP}/overlay"

copy_path() {
  local rel="$1"
  if [[ -e "${ROOT}/${rel}" ]]; then
    mkdir -p "$(dirname "${rel}")"
    rm -rf "./${rel}"
    cp -a "${ROOT}/${rel}" "./${rel}"
    echo "  + ${rel}"
  fi
}

copy_path "_internal/desk"
copy_path "routes/creator.py"
copy_path "services/creator_gate.py"
copy_path "services/creator_agent.py"
copy_path "services/creator_jarvis.py"
copy_path "services/creator_inquiries.py"
copy_path "services/creator_mail.py"
copy_path "knowledge/creator_jarvis.py"
copy_path "knowledge/creator_assistants.py"

echo "Creator overlay: merged"
