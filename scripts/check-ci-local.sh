#!/bin/sh
# Local CI parity for this repository (CI-008).
# Host PATH tools at the pinned version first. The rest run in the ci-lint image.
# The policy checks come from commondevops at the ops-repo-ci pin, so a local run
# and CI use the same code. The checkout is cached outside the repository.
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${ROOT}"

IMAGE="ghcr.io/pirlruc/ci-lint@sha256:2794301842c92ac6c63b75bdae7ca4f833f4cc4d20ca28b23664bf0414af38b3"
PIN="$(sed -n 's|.*/ops-repo-ci\.yml@\([0-9a-f]\{40\}\).*|\1|p' .github/workflows/containerdevops-ci.yml)"
TOOLS="${XDG_CACHE_HOME:-${HOME}/.cache}/commondevops/${PIN}"

# A host tool counts only at the version that install-container-tools.sh pins. An
# older one passes here and fails in CI (CI-008). actionlint runs shellcheck.
pinned_version() {
	sed -n "s/^$1_VERSION=.*:-\([0-9.]*\)}.*/\1/p" "scripts/install-container-tools.sh"
}
host_matches() {
	command -v "$1" >/dev/null 2>&1 || return 1
	case "$1" in
	actionlint) actionlint -version | head -n 1 | grep -qx "$(pinned_version ACTIONLINT)" && host_matches shellcheck ;;
	shellcheck) shellcheck --version | grep -qx "version: $(pinned_version SHELLCHECK)" ;;
	hadolint) hadolint --version | grep -q " $(pinned_version HADOLINT)\$" ;;
	*) return 0 ;;
	esac
}

run_tool() {
	name="$1"
	shift
	if host_matches "${name}"; then
		echo "==> ${name} (host)"
		"$@"
		return 0
	fi
	echo "==> ${name} (docker)"
	docker run --rm -v "${ROOT}:/src" -w /src "${IMAGE}" "$@"
}

fetch_tools() {
	if [ -f "${TOOLS}/.complete" ]; then
		return 0
	fi
	echo "==> fetch commondevops ${PIN}"
	mkdir -p "${TOOLS}"
	git -C "${TOOLS}" init -q
	git -C "${TOOLS}" fetch -q --depth 1 https://github.com/pirlruc/commondevops.git "${PIN}"
	git -C "${TOOLS}" checkout -q FETCH_HEAD
	: >"${TOOLS}/.complete"
}

if [ -z "${PIN}" ]; then
	echo "error: no ops-repo-ci pin in .github/workflows/containerdevops-ci.yml" >&2
	exit 1
fi
fetch_tools

echo "==> submodule pins"
sh scripts/check-submodule-pins.sh

run_tool actionlint actionlint -color=false .github/workflows/*.yml
run_tool shellcheck shellcheck scripts/*.sh
# DOCKER-LINT-001. The threshold that container-lint uses.
LEVEL="$(sed -n 's/^hadolint_failure_threshold: *\([a-z]*\).*/\1/p' docs/guardrails/docker/profile.thresholds.yml)"
run_tool hadolint hadolint --failure-threshold "${LEVEL:?no hadolint_failure_threshold}" docker/ci-container/Dockerfile docker/ci-container/Dockerfile.alpine

echo "==> script tests"
uv venv -q --python 3.13 --allow-existing .venv
uv pip install -q --python .venv/bin/python --require-hashes -r scripts/requirements-test.txt
.venv/bin/python -m pytest -q scripts

echo "==> workflow policy (CI-025, CI-034, CI-058, CI-071)"
.venv/bin/python "${TOOLS}/scripts/check_concurrency_groups.py" .github/workflows
.venv/bin/python "${TOOLS}/scripts/check_workflow_permissions.py" .github/workflows
.venv/bin/python "${TOOLS}/scripts/check_workflow_jobs.py" .github/workflows

echo "==> scanner ignore horizon (DOCKER-SEC-001)"
.venv/bin/python "${TOOLS}/scripts/check_ignore_horizon.py" .

echo "==> suppression diff (CI-067)"
BASE_REF="${CONTAINERDEVOPS_BASE_REF:-origin/main}"
if ! git rev-parse --verify --quiet "${BASE_REF}^{commit}" >/dev/null; then
	echo "error: ${BASE_REF} is missing. Run git fetch, or set CONTAINERDEVOPS_BASE_REF." >&2
	exit 1
fi
python3 scripts/check_suppressions.py --base "${BASE_REF}"

echo "==> markdown links (DOC-LINT-001)"
python3 scripts/lint-doc-links.py --root .

echo "==> issues manifest"
.venv/bin/python .github/scaffold/scripts/issues-sync.py --yaml docs/issues.yml --validate-only

echo "==> agent instructions"
.venv/bin/python .github/scaffold/scripts/render-agent-instructions.py --check --budget

echo "==> published image pins (CI-062)"
if command -v gh >/dev/null 2>&1; then
	.venv/bin/python "${TOOLS}/scripts/check_release_digests.py" .
else
	echo "note: gh is not on PATH. CI runs this check."
fi

echo "==> docker scans"
sh scripts/check-ci-docker.sh

echo "Local CI parity finished."
