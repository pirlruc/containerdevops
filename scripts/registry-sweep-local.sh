#!/usr/bin/env bash
# End-to-end check of registry_sweep.py against a local registry (CDO-SWEEP-001).
# A published tag is an index over the manifest of ci-run-1; ci-run-2 is an
# orphan. The sweep must keep ci-run-1 and delete only ci-run-2. The versions API
# comes from a gh stub built from the real digests; the indexes are read from the
# registry with docker buildx imagetools, as on GitHub.
#
# Usage: bash scripts/registry-sweep-local.sh   (needs docker; port 5000 free)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REGISTRY_IMAGE="registry:2@sha256:a3d8aaa63ed8681a604f1dea0aa03f100d5895b6a58ace528858a7b332415373"
REPO="localhost:5000/o/app"
WORK="$(mktemp -d)"
NAME="registry-sweep-local-$$"
cleanup() {
	docker rm -f "${NAME}" >/dev/null 2>&1 || true
	rm -rf "${WORK}"
}
trap cleanup EXIT

docker run -d --rm --name "${NAME}" -p 5000:5000 "${REGISTRY_IMAGE}" >/dev/null
for _ in $(seq 1 30); do
	curl -fsS http://localhost:5000/v2/ >/dev/null 2>&1 && break
	sleep 1
done

for run in 1 2; do
	printf 'FROM scratch\nCOPY run.txt /run.txt\n' >"${WORK}/Dockerfile"
	echo "${run}" >"${WORK}/run.txt"
	docker buildx build --quiet --provenance=false --sbom=false --platform linux/amd64 \
		--output "type=image,name=${REPO}:ci-run-${run}-app,push=true,registry.insecure=true" "${WORK}" >/dev/null
done
docker buildx imagetools create -t "${REPO}:1.0.0" "${REPO}:ci-run-1-app" >/dev/null 2>&1

D_PUB="sha256:$(docker buildx imagetools inspect --raw "${REPO}:1.0.0" | sha256sum | cut -d' ' -f1)"
D_ONE="sha256:$(docker buildx imagetools inspect --raw "${REPO}:ci-run-1-app" | sha256sum | cut -d' ' -f1)"
D_TWO="sha256:$(docker buildx imagetools inspect --raw "${REPO}:ci-run-2-app" | sha256sum | cut -d' ' -f1)"

mkdir "${WORK}/bin"
cat >"${WORK}/bin/gh" <<STUB
#!/bin/sh
case "\$*" in
*DELETE*) echo "\$*" >> "${WORK}/deleted"; exit 0 ;;
esac
cat <<JSON
[[{"id":1,"name":"${D_PUB}","updated_at":"2026-01-01T00:00:00Z","metadata":{"container":{"tags":["1.0.0"]}}},
  {"id":2,"name":"${D_ONE}","updated_at":"2026-01-01T00:00:00Z","metadata":{"container":{"tags":["ci-run-1-app"]}}},
  {"id":3,"name":"${D_TWO}","updated_at":"2026-01-01T00:00:00Z","metadata":{"container":{"tags":["ci-run-2-app"]}}}]]
JSON
STUB
chmod +x "${WORK}/bin/gh"

PATH="${WORK}/bin:${PATH}" python3 "${ROOT}/scripts/registry_sweep.py" \
	--owner o --package app --registry localhost:5000 --days 1 --delete | tee "${WORK}/out"

grep -q "version 2 (ci-run-1-app) stays" "${WORK}/out"
[[ "$(cat "${WORK}/deleted")" == "api -X DELETE /users/o/packages/container/app/versions/3" ]]
echo "registry sweep: the referenced handoff stays and only the orphan is deleted"
