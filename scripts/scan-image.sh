#!/usr/bin/env bash
# Shared image scan used by container-scan and the in-job scan on container-build.
# DOCKER-SEC-001 (vuln) and DOCKER-SEC-005 (vuln,secret by default).
#
# Usage: scan-image.sh trivy|syft|grype|ignored
#   ignored says which vulnerabilities of the Trivy ignore file have a fixed
#   package now, or left the image. FAIL_ON_FIXED=true fails on a fix.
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

cmd="${1:?subcommand required: trivy|syft|grype|ignored}"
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

# Print the Trivy ignore file that applies, or nothing.
ignore_file() {
	if [[ "${IGNOREFILE}" == "none" ]]; then
		return 0
	elif [[ -n "${IGNOREFILE}" && ! -f "${IGNOREFILE}" ]]; then
		echo "error: ignorefile path not found: ${IGNOREFILE}" >&2
		return 1
	elif [[ -n "${IGNOREFILE}" ]]; then
		printf '%s\n' "${IGNOREFILE}"
	elif [[ -f .trivyignore.yaml ]]; then
		echo .trivyignore.yaml
	elif [[ -f .trivyignore ]]; then
		echo .trivyignore
	fi
}

# Print the vulnerability ids of an ignore file.
ignored_ids() {
	case "$1" in
	*.yml | *.yaml)
		awk '/^[^[:space:]#-]/ { on = ($0 ~ /^vulnerabilities:/) }
			on && /^[[:space:]]*(-[[:space:]]+)?id:/ {
				sub(/^[^:]*:[[:space:]]*/, ""); sub(/[[:space:]#].*$/, ""); gsub(/["\047]/, ""); print }' "$1"
		;;
	*) awk '$1 ~ /^(CVE|GHSA)-/ { print $1 }' "$1" ;;
	esac
}

# Say one line of the report, also in the job summary.
say() {
	echo "$1"
	if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
		echo "- ${1#::warning::}" >>"${GITHUB_STEP_SUMMARY}"
	fi
}

report_ignored() {
	local file ids id rows row fixed=0
	file="$(ignore_file)"
	if [[ -z "${file}" ]]; then
		echo "no Trivy ignore file applies"
		return 0
	fi
	ids="$(ignored_ids "${file}" | sort -u)"
	if [[ -z "${ids}" ]]; then
		# A list that reads as empty would pass without a look (CI-035).
		if grep -Eq '(CVE|GHSA)-' <(grep -v '^[[:space:]]*#' "${file}"); then
			echo "error: cannot read the vulnerability ids of ${file}; write each entry as '- id: ...'" >&2
			return 1
		fi
		echo "${file} ignores no vulnerability"
		return 0
	fi
	VEX_WORK="$(mktemp -d)"
	NO_IGNORES="${VEX_WORK}/none.yaml"
	: >"${NO_IGNORES}"
	trivy image --scanners vuln --pkg-types "${PKG_TYPES}" --ignorefile "${NO_IGNORES}" \
		--format json --output "${VEX_WORK}/all.json" "${IMAGE}"
	while IFS= read -r id; do
		rows="$(jq -r --arg id "${id}" '[.Results[]?.Vulnerabilities[]? | select(.VulnerabilityID == $id)]
			| if length == 0 then "gone"
			  else .[] | select((.FixedVersion // "") != "") | "\(.PkgName) \(.InstalledVersion) has a fix in \(.FixedVersion)"
			  end' "${VEX_WORK}/all.json" | sort -u)"
		if [[ "${rows}" == "gone" ]]; then
			say "::warning::${id} is ignored, and the image no longer has it. Remove the entry from ${file}."
		elif [[ -z "${rows}" ]]; then
			say "${id} is ignored and has no fixed package"
		else
			fixed=1
			while IFS= read -r row; do
				say "::warning::${id} is ignored, and ${row}"
			done <<<"${rows}"
		fi
	done <<<"${ids}"
	if ((fixed)) && [[ "${FAIL_ON_FIXED:-false}" == "true" ]]; then
		echo "error: an ignored vulnerability has a fixed package" >&2
		return 1
	fi
}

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
ignored)
	report_ignored
	;;
*)
	echo "error: unknown subcommand '${cmd}' (trivy|syft|grype|ignored)" >&2
	exit 2
	;;
esac
