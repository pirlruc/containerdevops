#!/bin/sh
# DOCKER-LINT-005. FATAL fails. WARN is printed and does not fail.
# Usage: dockle-image.sh IMAGE
# Env:   DOCKLE_IGNORE        space-separated checkpoint codes to ignore
#        DOCKLE_ACCEPT_FILES  space-separated file names that are not credentials
# Both are empty by default. An exemption belongs to one image, so its caller
# passes it.
# CDO-DOCKLE-002: accept official nginx KEY_SHA512 checksum and ignore
# DKL-DI-0005 when every alert is the upstream apt-get dist-clean pattern.
set -eu

image="${1:?image ref}"
dockle_image="docker.io/goodwithtech/dockle:v0.4.15@sha256:eade932f793742de0aa8755406c7677cd7696f8675b6180926f7eeffa7abe6b9"

tmp_json="$(mktemp)"
local_tag=""
cleanup() {
	rm -f "${tmp_json}"
	if [ -n "${local_tag}" ]; then
		docker rmi "${local_tag}" >/dev/null 2>&1 || true
	fi
}
trap cleanup EXIT

# dockle compares a digest reference with the manifest that the daemon exports,
# and the two never match. Scan the pulled image through a local tag instead.
target="${image}"
case "${image}" in
*@sha256:*)
	local_tag="dockle-target:$$"
	docker tag "${image}" "${local_tag}"
	target="${local_tag}"
	;;
esac

set --
for code in ${DOCKLE_IGNORE:-}; do
	set -- "$@" --ignore "${code}"
done
for name in ${DOCKLE_ACCEPT_FILES:-}; do
	set -- "$@" --accept-file "${name}"
done

if ! docker run --rm \
	-v /var/run/docker.sock:/var/run/docker.sock \
	"${dockle_image}" \
	--accept-key KEY_SHA512 \
	"$@" \
	--format json \
	"${target}" >"${tmp_json}"; then
	# dockle prints its own errors on stdout.
	cat "${tmp_json}" >&2
	echo "dockle could not scan ${image}" >&2
	exit 1
fi

python3 - "${tmp_json}" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as fh:
    data = json.load(fh)

details = data.get("details") or []
fatal_count = 0
for item in details:
    code = item.get("code", "")
    level = str(item.get("level", "")).upper()
    title = item.get("title", "")
    alerts = item.get("alerts") or []
    if (
        level == "FATAL"
        and code == "DKL-DI-0005"
        and alerts
        and all("apt-get dist-clean" in str(a) for a in alerts)
    ):
        print(f"INFO  {code} (ignored upstream apt-get dist-clean): {title}")
        continue
    if level == "FATAL":
        fatal_count += 1
    elif level not in ("WARN", "INFO"):
        continue
    print(f"{level:<5s} {code}: {title}")
    for alert in alerts:
        print(f"  - {alert}")

if fatal_count > 0:
    sys.exit(1)
PY
