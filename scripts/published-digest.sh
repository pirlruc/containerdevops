#!/usr/bin/env bash
# SC-SIGN-001. Print the digest that the published tags of one package resolve
# to. A retag wraps a single-platform manifest in a new index, so the tag has
# another digest than the scanned manifest, and that digest needs a signature.
#
# Usage: TAGS="<one ref per line>" published-digest.sh <registry/owner/name>
# Tags of other packages (Docker Hub copies) are not signed and are skipped.
set -euo pipefail

package="${1:?package required, for example ghcr.io/owner/name}"
found=""
while IFS= read -r tag; do
	[[ "${tag}" == "${package}:"* ]] || continue
	digest="$(docker buildx imagetools inspect "${tag}" --format '{{.Manifest.Digest}}')"
	if [[ ! "${digest}" =~ ^sha256:[0-9a-f]{64}$ ]]; then
		echo "error: no digest for ${tag}" >&2
		exit 1
	fi
	if [[ -n "${found}" && "${digest}" != "${found}" ]]; then
		echo "error: ${tag} resolves to ${digest}, other tags to ${found}" >&2
		exit 1
	fi
	found="${digest}"
done <<<"${TAGS:?TAGS is required}"

if [[ -z "${found}" ]]; then
	echo "error: TAGS has no tag of ${package}" >&2
	exit 1
fi
printf '%s\n' "${found}"
