#!/bin/sh
# Push an image and retry a registry error (CDO-PUSHRETRY-001).
# Usage: push-with-retry.sh IMAGE
# Env:   PUSH_WAITS  seconds to wait before each new attempt (default "15 30",
#                    so three attempts). The last failed attempt fails the step
#                    (CI-035).
set -eu

image="${1:?image ref}"
waits="${PUSH_WAITS-15 30}"

attempt=1
for wait in ${waits} end; do
	echo "docker push attempt ${attempt}: ${image}"
	if docker push "${image}"; then
		exit 0
	fi
	if [ "${wait}" = end ]; then
		break
	fi
	echo "::warning::docker push attempt ${attempt} failed; next attempt in ${wait} s"
	sleep "${wait}"
	attempt=$((attempt + 1))
done
echo "docker push failed ${attempt} times: ${image}" >&2
exit 1
