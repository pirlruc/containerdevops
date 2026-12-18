#!/bin/sh
# DOCKER-LINT-005. FATAL fails. WARN is printed and does not fail.
# DKL-LI-0002 flags the single ci user as a duplicate of itself when the
# uid and the gid are both 1000. That is not a second account.
# settings.py is the semgrep and mcp module name, not a credential file.
# CDO-DOCKLE-002: accept official nginx KEY_SHA512 checksum and ignore
# DKL-DI-0005 when every alert is the upstream apt-get dist-clean pattern.
set -eu

image="${1:?image ref}"
dockle_image="docker.io/goodwithtech/dockle:v0.4.15@sha256:eade932f793742de0aa8755406c7677cd7696f8675b6180926f7eeffa7abe6b9"

tmp_json="$(mktemp)"
trap 'rm -f "${tmp_json}"' EXIT

docker run --rm \
	-v /var/run/docker.sock:/var/run/docker.sock \
	"${dockle_image}" \
	--accept-key KEY_SHA512 \
	--ignore DKL-LI-0002 \
	--accept-file settings.py \
	--format json \
	"${image}" >"${tmp_json}"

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
