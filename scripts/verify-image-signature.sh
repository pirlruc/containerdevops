#!/bin/sh
# SC-SIGN-002 and SC-PROV-001. Verify a keyless signature and an SLSA
# provenance attestation from the GitHub Actions OIDC issuer.
# REGISTRY_TOKEN is optional registry basic-auth for a private GHCR package.
set -eu

image="${1:?image ref}"
identity="${2:?certificate identity regexp}"
issuer="https://token.actions.githubusercontent.com"
cosign_image="ghcr.io/sigstore/cosign/cosign:v3.1.6@sha256:7d08ec40d6f6fd9ced81a498c367ee6d4dd90d73218f58a791f78661bdbef769"
user="${REGISTRY_USERNAME:-github}"

run_cosign() {
	if [ -n "${REGISTRY_TOKEN:-}" ]; then
		docker run --rm "${cosign_image}" "$@" \
			--registry-username "${user}" \
			--registry-password "${REGISTRY_TOKEN}" \
			"${image}"
	else
		docker run --rm "${cosign_image}" "$@" "${image}"
	fi
}

run_cosign verify \
	--certificate-identity-regexp "${identity}" \
	--certificate-oidc-issuer "${issuer}"

run_cosign   verify-attestation \
    --type https://slsa.dev/provenance/v1 \
	--certificate-identity-regexp "${identity}" \
	--certificate-oidc-issuer "${issuer}"
