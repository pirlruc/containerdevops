#!/bin/sh
# Local CI parity for this repository (CI-008).
# Host PATH tools first. A missing tool runs in the pinned ci-lint image.
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${ROOT}"

IMAGE="ghcr.io/pirlruc/ci-lint@sha256:32b4fca12dd64103d46505136c64c6880123168ef8eaf991269688ff4b7c3a4e"

run_tool() {
	name="$1"
	shift
	if command -v "${name}" >/dev/null 2>&1; then
		echo "==> ${name} (host)"
		"$@"
		return 0
	fi
	echo "==> ${name} (docker)"
	docker run --rm -v "${ROOT}:/src" -w /src "${IMAGE}" "$@"
}

echo "==> submodule pins"
sh scripts/check-submodule-pins.sh

run_tool actionlint actionlint -color=false .github/workflows/*.yml

echo "==> concurrency groups (CI-058)"
python3 scripts/check_concurrency_groups.py .github/workflows
run_tool shellcheck shellcheck scripts/*.sh
run_tool hadolint hadolint docker/ci-container/Dockerfile docker/ci-container/Dockerfile.alpine

echo "==> docker scans"
sh scripts/check-ci-docker.sh

echo "Local CI parity finished."
