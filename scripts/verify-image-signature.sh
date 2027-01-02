#!/bin/sh
# SC-SIGN-002 and SC-PROV-001. Verify a keyless signature and an SLSA
# provenance attestation from the GitHub Actions OIDC issuer.
# REGISTRY_TOKEN is optional registry basic-auth for a private GHCR package.
# The third argument is signature, attestation, or all (default). The optional
# fourth argument is the repository whose run made the signature.
set -eu

image="${1:?image ref}"
identity="${2:?certificate identity regexp}"
mode="${3:-all}"
repository="${4:-}"
issuer="https://token.actions.githubusercontent.com"
cosign_image="ghcr.io/sigstore/cosign/cosign:v3.1.6@sha256:7d08ec40d6f6fd9ced81a498c367ee6d4dd90d73218f58a791f78661bdbef769"
user="${REGISTRY_USERNAME:-github}"

case "${mode}" in
signature | attestation | all) ;;
*)
	echo "mode must be signature, attestation, or all" >&2
	exit 2
	;;
esac

# An argument is visible in the process list, so the token goes in a config
# file that only this user can read. printf is a shell builtin. Docker Desktop
# shares the home directory and not /tmp.
config_dir="$(mktemp -d "${RUNNER_TEMP:-${HOME}}/cosign-config.XXXXXX")"
trap 'rm -rf "${config_dir}"' EXIT
if [ -n "${REGISTRY_TOKEN:-}" ]; then
	auth="$(printf '%s:%s' "${user}" "${REGISTRY_TOKEN}" | base64 | tr -d '\n')"
	(
		umask 077
		printf '{"auths":{"%s":{"auth":"%s"}}}\n' "${image%%/*}" "${auth}" >"${config_dir}/config.json"
	)
fi

run_cosign() {
	docker run --rm --user "$(id -u):$(id -g)" --tmpfs /tmp:mode=1777 \
		--env HOME=/tmp --env DOCKER_CONFIG=/docker-config \
		--volume "${config_dir}:/docker-config:ro" \
		"${cosign_image}" "$@" "${image}"
}

if [ "${mode}" = "signature" ] || [ "${mode}" = "all" ]; then
	run_cosign verify \
		--certificate-identity-regexp "${identity}" \
		--certificate-oidc-issuer "${issuer}" \
		${repository:+--certificate-github-workflow-repository "${repository}"}
fi

if [ "${mode}" = "attestation" ] || [ "${mode}" = "all" ]; then
	run_cosign verify-attestation \
		--type https://slsa.dev/provenance/v1 \
		--certificate-identity-regexp "${identity}" \
		--certificate-oidc-issuer "${issuer}" \
		${repository:+--certificate-github-workflow-repository "${repository}"}
fi
