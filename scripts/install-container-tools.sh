#!/usr/bin/env bash
# Install pinned container tooling into $HOME/.local/bin (CI) when PATH has
# no copy or another release.
# Optional: INSTALL_ONLY=hadolint,actionlint  (comma-separated) to skip other tools.
#
# Tool versions are NOT Dependabot-managed (github-actions + docker only). Bump
# manually when a release note or CVE warrants it; each constant carries its
# upstream releases URL. Digests are SHA256 of the downloaded artifact for the
# pinned version — refresh them together with the version bump.
set -euo pipefail
DEST="${HOME}/.local/bin"
mkdir -p "${DEST}"
export PATH="${DEST}:${PATH}"
# Two installs on one machine must not share a download.
WORK="$(mktemp -d)"
trap 'rm -rf "${WORK}"' EXIT

# https://github.com/hadolint/hadolint/releases
HADOLINT_VERSION="${HADOLINT_VERSION:-2.15.1}"
HADOLINT_SHA256="${HADOLINT_SHA256:-c7187db94eeeeca956519a6af171adc31453941a1e777961f6e680f697c8c507}"
# https://github.com/aquasecurity/trivy/releases
TRIVY_VERSION="${TRIVY_VERSION:-0.77.0}"
TRIVY_SHA256="${TRIVY_SHA256:-c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6}"
# https://github.com/anchore/syft/releases
SYFT_VERSION="${SYFT_VERSION:-1.57.2}"
SYFT_SHA256="${SYFT_SHA256:-ad92bd3ec1b94a3df01d4d0aec199afa9c42b72e86da436ff5f837914d32706b}"
# https://github.com/anchore/grype/releases
GRYPE_VERSION="${GRYPE_VERSION:-0.122.1}"
GRYPE_SHA256="${GRYPE_SHA256:-f1ba7e2917ee1395618de20a98da0aa7c0fb1788927797651047c50502a37538}"
# https://github.com/wagoodman/dive/releases
DIVE_VERSION="${DIVE_VERSION:-0.13.1}"
DIVE_SHA256="${DIVE_SHA256:-0970549eb4a306f8825a84145a2534153badb4d7dcf3febd1967c706367c3d0e}"
# https://github.com/GoogleContainerTools/container-structure-test/releases
CST_VERSION="${CST_VERSION:-1.22.1}"
CST_SHA256="${CST_SHA256:-fa35e89512a8978585f76cf41397956d2e3a30c62c2ad3fb857b1597074d14ca}"
# https://github.com/sigstore/cosign/releases
COSIGN_VERSION="${COSIGN_VERSION:-3.1.6}"
COSIGN_SHA256="${COSIGN_SHA256:-318a99ade4156a0c4113aa983b46c0a0830fa7896a096c63121ee47b610a94c6}"
# https://github.com/rhysd/actionlint/releases
ACTIONLINT_VERSION="${ACTIONLINT_VERSION:-1.7.12}"
ACTIONLINT_SHA256="${ACTIONLINT_SHA256:-8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8}"
# https://github.com/koalaman/shellcheck/releases
SHELLCHECK_VERSION="${SHELLCHECK_VERSION:-0.12.0}"
SHELLCHECK_SHA256="${SHELLCHECK_SHA256:-28827970d4166f58329182a0593f506ea54b40e34f18414ff43392baff9dc754}"

verify_sha256() {
	local file="$1"
	local expected="$2"
	local actual
	actual="$(sha256sum "${file}" | awk '{print $1}')"
	if [[ "${actual}" != "${expected}" ]]; then
		echo "error: SHA256 mismatch for ${file}" >&2
		echo "  expected: ${expected}" >&2
		echo "  actual:   ${actual}" >&2
		return 1
	fi
}

should_install() {
	local name="$1"
	local only="${INSTALL_ONLY:-}"
	if [[ -z "${only}" ]]; then
		return 0
	fi
	[[ ",${only}," == *",${name},"* ]]
}

# The release a tool reports, or nothing. A source build in the CI images prints
# "dev" or 0.0.x, which is no release.
tool_release() {
	local name="$1" flag="--version" text
	case "${name}" in cosign | container-structure-test) flag="version" ;; esac
	text="$("${name}" "${flag}" 2>&1 </dev/null || true)"
	if [[ "${text}" =~ (^|[^0-9.])([0-9]+\.[0-9]+\.[0-9]+)([^0-9.]|$) && "${BASH_REMATCH[2]}" != 0.0.* ]]; then
		echo "${BASH_REMATCH[2]}"
	fi
}

# CI-039: a runner ships its own shellcheck, so presence on PATH is not enough.
install_pinned() {
	local name="$1" pinned="$2" found
	shift 2
	if ! should_install "${name}"; then
		return 0
	fi
	if command -v "${name}" >/dev/null 2>&1; then
		found="$(tool_release "${name}")"
		if [[ "${found}" == "${pinned}" ]]; then
			echo "${name} ${pinned}: already on PATH ($(command -v "${name}"))"
			return 0
		fi
		if [[ -z "${found}" ]]; then
			echo "note: ${name} on PATH ($(command -v "${name}")) reports no release, so it was not compared with ${pinned}"
			return 0
		fi
		echo "${name} ${found} on PATH is not the pinned ${pinned}"
	fi
	echo "Installing ${name} ${pinned}…"
	"$@"
	hash -r
	found="$(tool_release "${name}")"
	if [[ "${found}" != "${pinned}" ]]; then
		echo "error: ${name} on PATH is '${found:-missing}' after the install, not ${pinned} (PATH=${PATH})" >&2
		return 1
	fi
}

# A transport failure is retried. A checksum mismatch is not (CI-054).
fetch() {
	curl --retry 3 --retry-delay 2 --retry-all-errors -sSfL -o "$2" "$1" || return 1
	verify_sha256 "$2" "$3"
}
# Download a program, or one member of an archive, into DEST.
install_program() {
	local name="$1" url="$2" sum="$3"
	fetch "${url}" "${WORK}/${name}" "${sum}" || return 1
	install -m 0755 "${WORK}/${name}" "${DEST}/${name}"
}
install_member() {
	local name="$1" url="$2" sum="$3" member="${4:-$1}"
	fetch "${url}" "${WORK}/${name}.archive" "${sum}" || return 1
	tar -xf "${WORK}/${name}.archive" -C "${WORK}" "${member}" || return 1
	install -m 0755 "${WORK}/${member}" "${DEST}/${name}"
}

GH="https://github.com"
install_pinned hadolint "${HADOLINT_VERSION}" install_program hadolint \
	"${GH}/hadolint/hadolint/releases/download/v${HADOLINT_VERSION}/hadolint-linux-x86_64" "${HADOLINT_SHA256}"
install_pinned shellcheck "${SHELLCHECK_VERSION}" install_member shellcheck \
	"${GH}/koalaman/shellcheck/releases/download/v${SHELLCHECK_VERSION}/shellcheck-v${SHELLCHECK_VERSION}.linux.x86_64.tar.xz" "${SHELLCHECK_SHA256}" \
	"shellcheck-v${SHELLCHECK_VERSION}/shellcheck"
# Direct release tarball — aqua install.sh is flaky under Actions rate limits.
install_pinned trivy "${TRIVY_VERSION}" install_member trivy \
	"${GH}/aquasecurity/trivy/releases/download/v${TRIVY_VERSION}/trivy_${TRIVY_VERSION}_Linux-64bit.tar.gz" "${TRIVY_SHA256}"
install_pinned syft "${SYFT_VERSION}" install_member syft \
	"${GH}/anchore/syft/releases/download/v${SYFT_VERSION}/syft_${SYFT_VERSION}_linux_amd64.tar.gz" "${SYFT_SHA256}"
install_pinned grype "${GRYPE_VERSION}" install_member grype \
	"${GH}/anchore/grype/releases/download/v${GRYPE_VERSION}/grype_${GRYPE_VERSION}_linux_amd64.tar.gz" "${GRYPE_SHA256}"
install_pinned dive "${DIVE_VERSION}" install_member dive \
	"${GH}/wagoodman/dive/releases/download/v${DIVE_VERSION}/dive_${DIVE_VERSION}_linux_amd64.tar.gz" "${DIVE_SHA256}"
install_pinned container-structure-test "${CST_VERSION}" install_program container-structure-test \
	"${GH}/GoogleContainerTools/container-structure-test/releases/download/v${CST_VERSION}/container-structure-test-linux-amd64" "${CST_SHA256}"
install_pinned cosign "${COSIGN_VERSION}" install_program cosign \
	"${GH}/sigstore/cosign/releases/download/v${COSIGN_VERSION}/cosign-linux-amd64" "${COSIGN_SHA256}"
install_pinned actionlint "${ACTIONLINT_VERSION}" install_member actionlint \
	"${GH}/rhysd/actionlint/releases/download/v${ACTIONLINT_VERSION}/actionlint_${ACTIONLINT_VERSION}_linux_amd64.tar.gz" "${ACTIONLINT_SHA256}"

echo "Tool install complete. PATH=${PATH}"
# Later steps do not inherit this process PATH. GitHub-hosted images
# already include ~/.local/bin; a self-hosted runner does not.
if [[ -n "${GITHUB_PATH:-}" ]]; then
	echo "${DEST}" >>"${GITHUB_PATH}"
fi
