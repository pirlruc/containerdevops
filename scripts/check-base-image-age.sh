#!/usr/bin/env bash
# DOCKER-BUILD-006 — fail when the final-stage base image is older than max_age_days.
#
# Usage: check-base-image-age.sh <Dockerfile> <max_age_days>
# Env:   BUILD_ARGS  newline-separated KEY=value overlay (same shape as build-args).
# Requires: docker, python3.
# Only the base of the final stage is checked, through stage aliases. Builder and
# COPY --from images are tool pins, and the host docker CLI is not logged in to
# dhi.io even when buildx is.
set -euo pipefail

DOCKERFILE="${1:?Dockerfile path required}"
MAX_DAYS="${2:?max age days required}"
# CDO-AGE-001: warn this many days before the hard gate, so that both land
# before a tag is pushed.
WARN_LEAD_DAYS=7

if [[ ! -f "${DOCKERFILE}" ]]; then
	echo "error: Dockerfile not found: ${DOCKERFILE}" >&2
	exit 2
fi
if ! [[ "${MAX_DAYS}" =~ ^[0-9]+$ ]]; then
	echo "error: max_age_days must be an integer, got '${MAX_DAYS}'" >&2
	exit 2
fi
if ! command -v docker >/dev/null 2>&1; then
	echo "error: docker is required" >&2
	exit 2
fi

ref="$(python3 "$(dirname "$0")/image_refs.py" final-base "${DOCKERFILE}")"
if [[ -z "${ref}" ]]; then
	echo "The final stage of ${DOCKERFILE} is scratch; it has no base image to check"
	exit 0
fi

echo "Inspecting ${ref}"
if ! docker pull --quiet "${ref}" >/dev/null; then
	echo "error: pull failed for ${ref}" >&2
	exit 1
fi

# Seconds since 1970, or nothing. A reproducible build sets the date to year 1,
# 1970, or 1980, which is no build date.
real_date() {
	local epoch
	# GNU date reads an empty string as today.
	[[ -n "$1" ]] || return 0
	epoch="$(date -u -d "$1" +%s 2>/dev/null || true)"
	if [[ "${epoch}" =~ ^[0-9]+$ ]] && ((epoch >= 946684800)); then
		echo "${epoch}"
	fi
}
created="$(docker image inspect "${ref}" --format '{{.Created}}' 2>/dev/null || true)"
epoch="$(real_date "${created}")"
if [[ -z "${epoch}" ]]; then
	created="$(docker image inspect "${ref}" --format '{{index .Config.Labels "org.opencontainers.image.created"}}' 2>/dev/null || true)"
	epoch="$(real_date "${created}")"
fi
if [[ -z "${epoch}" ]]; then
	echo "error: ${ref} has no build date, in the image or in org.opencontainers.image.created, so its age is unknown (DOCKER-BUILD-006)" >&2
	exit 1
fi

age_days=$((($(date -u +%s) - epoch) / 86400))
echo "  created=${created} age_days=${age_days} max=${MAX_DAYS}"
if ((age_days >= MAX_DAYS)); then
	echo "error: ${ref} is ${age_days} days old (limit ${MAX_DAYS}) — DOCKER-BUILD-006" >&2
	exit 1
fi
if ((age_days >= MAX_DAYS - WARN_LEAD_DAYS)); then
	echo "warning: ${ref} is ${age_days} days old; base_image_max_age_days is ${MAX_DAYS}. Bump the digest before the gate fails (CDO-AGE-001)." >&2
fi
