#!/bin/sh
# Local CI (CI-008). Runs the jobs of containerdevops-ci.yml on this machine, with
# the commondevops version that the workflow pins, and names each job that only
# GitHub can run. The rest are checks that the workflow does not have.
#
# Usage: sh scripts/check-ci-local.sh [options of run-ops-local.sh]
set -eu
cd "$(dirname "$0")/.."

echo "==> markdown links (DOC-LINT-001)"
python3 scripts/lint-doc-links.py --root .
echo "==> agent instructions"
uv run --no-project --python 3.13 --with pyyaml==6.0.3 python \
	.github/scaffold/scripts/render-agent-instructions.py --check --budget
echo "==> one commondevops pin (CI-034)"
if [ "$(grep -rhoE 'pirlruc/commondevops/[^@]+@[0-9a-f]{40}' .github/workflows | sed 's/.*@//' | sort -u | wc -l)" -ne 1 ]; then
	echo "error: the workflows pin more than one commondevops version" >&2
	exit 1
fi

sh scripts/run-ops-local.sh .github/workflows/containerdevops-ci.yml "$@"
