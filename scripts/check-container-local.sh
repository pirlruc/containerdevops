#!/usr/bin/env bash
# Local CI parity for container gates (CI-008).
# The image versions match install-container-tools.sh; test_publish_safety.py checks that.
# Host PATH tools preferred; missing tools run via digest-pinned images.
#
# Resolution table (host → Docker fallback, digest-pinned CI-026):
# | Tool                      | Host preferred     | Docker fallback                         |
# |---------------------------|--------------------|-----------------------------------------|
# | hadolint                  | hadolint           | hadolint/hadolint:v2.15.1-alpine@sha256:a1d49ae1… |
# | trivy                     | trivy              | aquasec/trivy:0.77.0@sha256:6c905f47…   |
# | dive                      | dive               | wagoodman/dive:v0.13.1@sha256:f1886e6c… (matches Dockerfile) |
# | container-structure-test  | container-structure-test | ghcr.io/googlecontainertools/...:1.22.1@sha256:710da3ca… (matches Dockerfile) |
# | syft, grype               | installer pins only | install-container-tools.sh into ~/.cache/containerdevops-local/tools |
#
# Usage:
#   bash scripts/check-container-local.sh --dockerfile Dockerfile --context .
# Optional: --image NAME (skip build), --structure-test path, --skip-scan,
#           --advisory (do not fail on trivy or grype findings; default is blocking),
#           --no-ignorefile (skip ignorefile fallback; mirrors
#           container-scan.yml ignorefile=none),
#           --size-class application|ci_toolchain (DOCKER-PERF-001 vs 002),
#           --skip-age (skip DOCKER-BUILD-006 base-image age gate)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT}"

DOCKERFILE="Dockerfile"
CONTEXT="."
IMAGE=""
STRUCTURE_TEST=""
SKIP_SCAN=0
SKIP_AGE=0
ADVISORY=0
NO_IGNOREFILE=0
SIZE_CLASS="application"

while [[ $# -gt 0 ]]; do
	case "$1" in
	--dockerfile)
		DOCKERFILE="$2"
		shift 2
		;;
	--context)
		CONTEXT="$2"
		shift 2
		;;
	--image)
		IMAGE="$2"
		shift 2
		;;
	--structure-test)
		STRUCTURE_TEST="$2"
		shift 2
		;;
	--size-class)
		SIZE_CLASS="$2"
		shift 2
		;;
	--skip-scan)
		SKIP_SCAN=1
		shift
		;;
	--skip-age)
		SKIP_AGE=1
		shift
		;;
	--advisory)
		ADVISORY=1
		shift
		;;
	--no-ignorefile)
		NO_IGNOREFILE=1
		shift
		;;
	*)
		echo "Unknown arg: $1" >&2
		exit 2
		;;
	esac
done

if [[ ! -f "${DOCKERFILE}" ]]; then
	echo "error: Dockerfile not found: ${DOCKERFILE}" >&2
	exit 2
fi
if [[ ! -d "${CONTEXT}" ]]; then
	echo "error: context directory not found: ${CONTEXT}" >&2
	exit 2
fi

THRESHOLDS="${ROOT}/scripts/docker.profile.thresholds.yml"
if [[ ! -f "${THRESHOLDS}" ]]; then
	THRESHOLDS="${ROOT}/docs/guardrails/docker/profile.thresholds.yml"
fi
if [[ ! -f "${THRESHOLDS}" ]]; then
	echo "Missing ${THRESHOLDS}; init the guardrails submodule first." >&2
	exit 1
fi

MIN_EFF="$(bash "${ROOT}/scripts/read-thresholds.sh" min_image_efficiency_percent "${THRESHOLDS}")"
HADOLINT_LEVEL="$(bash "${ROOT}/scripts/read-thresholds.sh" hadolint_failure_threshold "${THRESHOLDS}")"
MAX_AGE="$(bash "${ROOT}/scripts/read-thresholds.sh" base_image_max_age_days "${THRESHOLDS}")"
SEV="$(bash "${ROOT}/scripts/read-thresholds.sh" vuln_fail_on_severity "${THRESHOLDS}")"
SEV_UP="$(printf '%s' "${SEV}" | tr '[:lower:]' '[:upper:]')"
case "${SIZE_CLASS}" in
application) SIZE_KEY=image_max_size_mb ;;
ci_toolchain) SIZE_KEY=ci_image_max_size_mb ;;
*)
	echo "unknown --size-class '${SIZE_CLASS}' (application|ci_toolchain)" >&2
	exit 2
	;;
esac
MAX_MB="$(bash "${ROOT}/scripts/read-thresholds.sh" "${SIZE_KEY}" "${THRESHOLDS}")"

if ! command -v docker >/dev/null 2>&1; then
	echo "docker is required" >&2
	exit 1
fi

echo "==> hadolint (${HADOLINT_LEVEL})"
if command -v hadolint >/dev/null 2>&1; then
	hadolint --failure-threshold "${HADOLINT_LEVEL}" "${DOCKERFILE}"
else
	docker run --rm -i hadolint/hadolint:v2.15.1-alpine@sha256:a1d49ae1a4e83c1dbad26b8c1ad7588c8bd1e04f4866b34ad3cac50335198552 \
		hadolint --failure-threshold "${HADOLINT_LEVEL}" - <"${DOCKERFILE}"
fi

if ((SKIP_AGE == 0)); then
	echo "==> base image age (max ${MAX_AGE} days)"
	bash "${ROOT}/scripts/check-base-image-age.sh" "${DOCKERFILE}" "${MAX_AGE}"
fi

if [[ -z "${IMAGE}" ]]; then
	IMAGE="containerdevops-local:$(date +%s)"
	echo "==> buildx build → ${IMAGE}"
	docker buildx build --load -t "${IMAGE}" -f "${DOCKERFILE}" "${CONTEXT}"
fi

if [[ -n "${STRUCTURE_TEST}" ]]; then
	if [[ ! -f "${STRUCTURE_TEST}" ]]; then
		echo "error: structure-test config not found: ${STRUCTURE_TEST}" >&2
		exit 2
	fi
	echo "==> container-structure-test"
	if command -v container-structure-test >/dev/null 2>&1; then
		container-structure-test test --image "${IMAGE}" --config "${STRUCTURE_TEST}"
	else
		docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
			-v "${PWD}:/work:ro" -w /work \
			ghcr.io/googlecontainertools/container-structure-test:1.22.1@sha256:710da3ca8ed29a42423315592f74f02df4e3d2ba19f1df7257bd481ea75ba5aa \
			test --image "${IMAGE}" --config "${STRUCTURE_TEST}"
	fi
fi

echo "==> image size"
bash "${ROOT}/scripts/check-image-size.sh" "${IMAGE}" "${MAX_MB}"

echo "==> dive efficiency (min ${MIN_EFF}%)"
DIVE_JSON="${ROOT}/dive-report.json"
rm -f "${DIVE_JSON}"
set +e
if command -v dive >/dev/null 2>&1; then
	dive --ci --json "${DIVE_JSON}" "${IMAGE}"
	dive_rc=$?
else
	# Mount the repo (not /tmp) so Docker Desktop file-sharing includes the JSON path.
	docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
		-v "${ROOT}:/work" -w /work \
		wagoodman/dive:v0.13.1@sha256:f1886e6c32c094fc41a623c1989f5cb3e48aa766da5f0be233f911fc1d85ce10 \
		--ci --json /work/dive-report.json "${IMAGE}"
	dive_rc=$?
fi
set -e
if [[ ! -f "${DIVE_JSON}" || ! -s "${DIVE_JSON}" ]]; then
	echo "dive failed without JSON (exit ${dive_rc}) — not an efficiency miss" >&2
	if ((ADVISORY == 0)); then
		exit "${dive_rc}"
	fi
else
	bash "${ROOT}/scripts/check-image-efficiency.sh" "${MIN_EFF}" "${DIVE_JSON}"
fi

if ((SKIP_SCAN == 0)); then
	echo "==> trivy image"
	IGNORE=()
	if ((NO_IGNOREFILE == 1)); then
		echo "  --no-ignorefile: skipping Trivy ignorefiles"
	elif [[ -f "${CONTEXT}/.trivyignore.yaml" ]]; then
		IGNORE=(--ignorefile "${CONTEXT}/.trivyignore.yaml")
	elif [[ -f .trivyignore.yaml ]]; then
		IGNORE=(--ignorefile .trivyignore.yaml)
	elif [[ -f .trivyignore ]]; then
		IGNORE=(--ignorefile .trivyignore)
	fi
	set +e
	if command -v trivy >/dev/null 2>&1; then
		trivy image --scanners vuln,secret --severity "CRITICAL,${SEV_UP}" --pkg-types library --exit-code 1 "${IGNORE[@]}" "${IMAGE}"
	else
		# Resolve ignorefile paths inside the container mount at /work
		DIGNORE=()
		if [[ ${#IGNORE[@]} -gt 0 ]]; then
			ig="${IGNORE[1]}"
			if [[ "${ig}" == /* ]]; then
				rel="${ig#"${PWD}"/}"
				DIGNORE=(--ignorefile "/work/${rel}")
			else
				DIGNORE=(--ignorefile "/work/${ig}")
			fi
		fi
		docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
			-v "${PWD}:/work:ro" -w /work \
			aquasec/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36 image --scanners vuln,secret --severity "CRITICAL,${SEV_UP}" --pkg-types library --exit-code 1 \
			"${DIGNORE[@]}" "${IMAGE}"
	fi
	trc=$?
	set -e
	if ((trc != 0)); then
		if ((ADVISORY == 1)); then
			echo "trivy findings (advisory — continuing)"
		else
			echo "trivy findings (blocking). Pass --advisory to continue." >&2
			exit "${trc}"
		fi
	fi
fi

if ((SKIP_SCAN == 0)); then
	# The scan job also blocks on Grype over a library-only Syft SBOM. Trivy skips a
	# Python module that a distribution package installed; Syft lists it. Run the
	# same scan-image.sh commands with the installer's pinned syft and grype. They
	# go into a cache folder, not onto the user's PATH (CDO-LOCALSCAN-001).
	echo "==> syft and grype (as the scan job)"
	TOOLS_HOME="${XDG_CACHE_HOME:-${HOME}/.cache}/containerdevops-local/tools"
	HOME="${TOOLS_HOME}" INSTALL_ONLY=syft,grype bash "${ROOT}/scripts/install-container-tools.sh"
	SCAN_DIR="$(mktemp -d)"
	GRYPE_IGNORE=""
	if ((NO_IGNOREFILE == 1)); then
		GRYPE_IGNORE="none"
	fi
	# Syft reads the image from DOCKER_HOST, not from the docker context. With
	# Docker Desktop the image is only in the context's daemon.
	DAEMON="${DOCKER_HOST:-$(docker context inspect --format '{{.Endpoints.docker.Host}}')}"
	export PATH="${TOOLS_HOME}/.local/bin:${PATH}" IMAGE RESULTS_DIR="${SCAN_DIR}" PKG_TYPES=library IGNOREFILE="${GRYPE_IGNORE}"
	if ! DOCKER_HOST="${DAEMON}" bash "${ROOT}/scripts/scan-image.sh" syft; then
		rm -rf "${SCAN_DIR}"
		echo "syft could not read ${IMAGE}, so grype has nothing to scan (CI-035)" >&2
		exit 1
	fi
	set +e
	SEV="${SEV}" bash "${ROOT}/scripts/scan-image.sh" grype
	grc=$?
	set -e
	rm -rf "${SCAN_DIR}"
	if ((grc != 0)); then
		if ((ADVISORY == 1)); then
			echo "grype findings (advisory — continuing)"
		else
			echo "grype findings (blocking). Pass --advisory to continue." >&2
			exit "${grc}"
		fi
	fi
fi

echo "Local container checks finished for ${IMAGE}."
