#!/usr/bin/env bash
# Scan or verify each image of a list (DOCKER-SEC-001, SC-SIGN-002). Usage:
#   check-images.sh scan   < images   # Trivy, Syft, and Grype for each one
#   check-images.sh verify < images   # signature of the images below VERIFY_PREFIXES
# scan    reads the variables of scan-image.sh. Its results are in
#         RESULTS_DIR/<number>-<name>, and RESULTS_DIR/trivy.sarif has all of them.
# verify  reads VERIFY_PREFIXES, IDENTITY, VERIFY_MODE (signature, attestation, or
#         all), and ALLOW_NO_MATCH.
# Every image runs before the script fails, so one finding does not hide another.
set -euo pipefail

mode="${1:?usage: $0 scan|verify}"
here="$(cd "$(dirname "$0")" && pwd)"
export RESULTS_DIR="${RESULTS_DIR:-scan-results}"
mapfile -t images < <(grep -v '^[[:space:]]*$' || true)
if ((${#images[@]} == 0)); then
	echo "::error::the list has no image (CI-035)"
	exit 1
fi
failed=()

scan() {
	local image name number=0 root="${RESULTS_DIR}" upper lower
	upper="$(tr '[:lower:]' '[:upper:]' <<<"${SEV:?SEV is required}")"
	lower="$(tr '[:upper:]' '[:lower:]' <<<"${SEV}")"
	for image in "${images[@]}"; do
		number=$((number + 1))
		name="${image%@*}"
		name="$(printf '%02d-%s' "${number}" "${name##*/}" | tr -c 'A-Za-z0-9._-' '-')"
		export IMAGE="${image}" RESULTS_DIR="${root}/${name}"
		echo "::group::${image}"
		SEV="${upper}" bash "${here}/scan-image.sh" trivy || failed+=("${image} (trivy)")
		if bash "${here}/scan-image.sh" syft; then
			SEV="${lower}" bash "${here}/scan-image.sh" grype || failed+=("${image} (grype)")
		else
			failed+=("${image} (syft)")
		fi
		echo "::endgroup::"
	done
	RESULTS_DIR="${root}"
	# One category accepts one run, so the results of all images go into one.
	# A scan that did not finish has no file. It is in the failed list.
	find "${root}" -mindepth 2 -name trivy.sarif -size +0 -print0 | sort -z | xargs -0r jq -s '.[0] + {runs: [.[0].runs[0] + {
		results: [.[].runs[].results[]? | del(.ruleIndex)],
		tool: {driver: (.[0].runs[0].tool.driver + {rules: ([.[].runs[].tool.driver.rules[]?] | unique_by(.id))})}}]}' \
		>"${root}/trivy.sarif"
	[[ -s "${root}/trivy.sarif" ]] || rm "${root}/trivy.sarif"
}

verify() {
	local image prefix matched=0
	: "${VERIFY_PREFIXES:?}" "${IDENTITY:?}"
	for image in "${images[@]}"; do
		for prefix in ${VERIFY_PREFIXES}; do
			[[ "${image}" == "${prefix%/}/"* ]] || continue
			matched=$((matched + 1))
			echo "::group::${image}"
			# The token is for GHCR. Another registry would reject it.
			REGISTRY_TOKEN="$([[ "${image}" == ghcr.io/* ]] && echo "${GHCR_TOKEN:-}")" \
				sh "${here}/verify-image-signature.sh" "${image}" "${IDENTITY}" "${VERIFY_MODE:-all}" >/dev/null || failed+=("${image}")
			echo "::endgroup::"
			break
		done
	done
	echo "${matched} of ${#images[@]} images are below: ${VERIFY_PREFIXES}"
	if ((matched == 0)) && [[ "${ALLOW_NO_MATCH:-false}" != "true" ]]; then
		echo "::error::no image is below ${VERIFY_PREFIXES}, so no signature was checked (CI-035)"
		exit 1
	fi
}

case "${mode}" in
scan) scan ;;
verify) verify ;;
*)
	echo "usage: $0 scan|verify" >&2
	exit 2
	;;
esac

for item in "${failed[@]}"; do
	echo "::error::${mode} failed: ${item}"
done
echo "${#images[@]} images, ${#failed[@]} failures"
((${#failed[@]} == 0))
