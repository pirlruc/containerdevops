#!/usr/bin/env bash
# Shared image scan used by container-scan and the in-job scan on container-build.
# DOCKER-SEC-001 (vuln) and DOCKER-SEC-005 (vuln,secret by default).
#
# Usage: scan-image.sh trivy|syft|grype
#   IMAGE        required image ref (local tag or registry digest)
#   PKG_TYPES    trivy --pkg-types (default os,library)
#   IGNOREFILE   path, empty (auto .trivyignore.yaml), or none (no Trivy or
#                Grype ignore applies, and .grype.yaml is not read)
#   SEV          fail threshold (trivy wants upper case, grype lower)
#   SCANNERS     trivy --scanners (default vuln,secret)
#   IMAGE_CONFIG_SCANNERS  trivy --image-config-scanners (default misconfig,secret; empty disables)
#   RESULTS_DIR  default scan-results
#   VENDOR_VEX   true hides the findings of +dhi packages that the image vendor
#                states as not affected (trivy only). Needs IGNOREFILE=none. The
#                caller allows it for advisory scans only.
set -euo pipefail

cmd="${1:?subcommand required: trivy|syft|grype}"
IMAGE="${IMAGE:?IMAGE is required}"
PKG_TYPES="${PKG_TYPES:-os,library}"
IGNOREFILE="${IGNOREFILE:-}"
SCANNERS="${SCANNERS:-vuln,secret}"
# ${var-default} so an explicit empty value disables the config scan.
IMAGE_CONFIG_SCANNERS="${IMAGE_CONFIG_SCANNERS-misconfig,secret}"
RESULTS_DIR="${RESULTS_DIR:-scan-results}"
mkdir -p "${RESULTS_DIR}"

# Trivy and Grype load .trivyignore and .grype.yaml from the working directory
# without a flag, so "none" must pass an empty file.
NO_IGNORES=""
VEX_WORK=""
if [[ "${IGNOREFILE}" == "none" ]]; then
	NO_IGNORES="$(mktemp --suffix=.yaml)"
fi
trap 'rm -rf "${NO_IGNORES}" "${VEX_WORK}"' EXIT

# Replace trivy.sarif by the filtered result and return the scan result. Return 2
# when the filter is not usable. The unfiltered result then stays in place.
filtered_scan() {
	local -a scan=(trivy image --scanners "${SCANNERS}" --pkg-types "${PKG_TYPES}" --severity "CRITICAL,${SEV}"
		"${CFG[@]}" "${CONFIG_SCAN[@]}" "${IGNORE[@]}" --format json)
	local helper
	helper="$(dirname "$0")/vendor_vex.py"
	"${scan[@]}" --output "${VEX_WORK}/before.json" "${IMAGE}" || return 2
	export XDG_DATA_HOME="${VEX_WORK}/home"
	python3 "${helper}" fetch "${VEX_WORK}/before.json" "${XDG_DATA_HOME}" \
		"${TRIVY_CACHE_DIR:-${HOME}/.cache/trivy}" || return 2
	"${scan[@]}" --skip-db-update --vex repo --skip-vex-repo-update --show-suppressed \
		--output "${VEX_WORK}/after.json" "${IMAGE}" || return 2
	python3 "${helper}" report "${VEX_WORK}/before.json" "${VEX_WORK}/after.json" "${VEX_WORK}/hidden.json" || return 2
	trivy convert --format sarif --output "${VEX_WORK}/trivy.sarif" "${VEX_WORK}/after.json" || return 2
	cp "${VEX_WORK}/trivy.sarif" "${VEX_WORK}/hidden.json" "${RESULTS_DIR}/"
	trivy convert --format table --exit-code 1 "${VEX_WORK}/after.json" || return 1
}

case "${cmd}" in
trivy)
	SEV="${SEV:?SEV is required}"
	CFG=()
	[[ -f trivy.yaml ]] && CFG=(--config trivy.yaml)
	IGNORE=()
	if [[ "${IGNOREFILE}" == "none" ]]; then
		echo "ignorefile=none — skipping Trivy ignorefiles"
		IGNORE=(--ignorefile "${NO_IGNORES}")
	elif [[ -n "${IGNOREFILE}" && -f "${IGNOREFILE}" ]]; then
		IGNORE=(--ignorefile "${IGNOREFILE}")
	elif [[ -n "${IGNOREFILE}" ]]; then
		echo "error: ignorefile path not found: ${IGNOREFILE}" >&2
		exit 1
	elif [[ -f .trivyignore.yaml ]]; then
		IGNORE=(--ignorefile .trivyignore.yaml)
	elif [[ -f .trivyignore ]]; then
		IGNORE=(--ignorefile .trivyignore)
	fi
	CONFIG_SCAN=()
	if [[ -n "${IMAGE_CONFIG_SCANNERS}" ]]; then
		CONFIG_SCAN=(--image-config-scanners "${IMAGE_CONFIG_SCANNERS}")
	fi
	trivy image --scanners "${SCANNERS}" --pkg-types "${PKG_TYPES}" \
		--severity "CRITICAL,${SEV}" \
		--format sarif --output "${RESULTS_DIR}/trivy.sarif" \
		"${CFG[@]}" "${CONFIG_SCAN[@]}" "${IGNORE[@]}" "${IMAGE}"
	if [[ "${VENDOR_VEX:-false}" == "true" ]]; then
		if [[ "${IGNOREFILE}" != "none" ]]; then
			echo "error: VENDOR_VEX needs IGNOREFILE=none, so that only the vendor statements hide a finding" >&2
			exit 2
		fi
		VEX_WORK="$(mktemp -d)"
		rc=0
		filtered_scan || rc=$?
		[[ "${rc}" -eq 2 ]] || exit "${rc}"
		echo "::warning::The vendor statements could not be applied. This is the unfiltered result."
	fi
	trivy image --scanners "${SCANNERS}" --pkg-types "${PKG_TYPES}" \
		--severity "CRITICAL,${SEV}" \
		--exit-code 1 "${CFG[@]}" "${CONFIG_SCAN[@]}" "${IGNORE[@]}" "${IMAGE}"
	;;
syft)
	SELECT=()
	if [[ "${PKG_TYPES}" == "library" ]]; then
		# Language packages only, the same scope as trivy --pkg-types library.
		SELECT=(--select-catalogers "python,javascript,java,dotnet,ruby,php,rust,dart,swift,go")
	fi
	# Grype reads the Syft JSON. It carries the function symbols of Go binaries,
	# so Grype reports an advisory only when the binary has the affected code.
	# CycloneDX and SPDX drop the symbols.
	SYFT_GOLANG_CAPTURE_SYMBOLS=all syft "${IMAGE}" "${SELECT[@]}" \
		-o "syft-json=${RESULTS_DIR}/sbom.syft.json" \
		-o "cyclonedx-json=${RESULTS_DIR}/sbom.cdx.json" \
		-o "spdx-json=${RESULTS_DIR}/sbom.spdx.json"
	;;
grype)
	SEV="${SEV:?SEV is required}"
	CFG=()
	if [[ -n "${NO_IGNORES}" ]]; then
		CFG=(--config "${NO_IGNORES}")
	elif [[ -f .grype.yaml ]]; then
		CFG=(--config .grype.yaml)
	fi
	if [[ -f "${RESULTS_DIR}/sbom.syft.json" ]]; then
		# Input for this step only. It is too large for the results artifact.
		trap 'rm -rf "${RESULTS_DIR}/sbom.syft.json" "${NO_IGNORES}"' EXIT
		grype "sbom:${RESULTS_DIR}/sbom.syft.json" "${CFG[@]}" --fail-on "${SEV}" \
			-o "json=${RESULTS_DIR}/grype.json"
	else
		grype "${IMAGE}" "${CFG[@]}" --fail-on "${SEV}" \
			-o "json=${RESULTS_DIR}/grype.json"
	fi
	;;
*)
	echo "error: unknown subcommand '${cmd}' (trivy|syft|grype)" >&2
	exit 2
	;;
esac
