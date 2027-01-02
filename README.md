# containerdevops

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

Reusable GitHub Actions workflows to build, scan, and publish OCI images.

Templates cover hadolint, buildx, container-structure-test, Trivy, Syft, Grype,
an SBOM, signing, GHCR and Docker Hub, KICS, Compose Spec validation, and the
`ci-container` toolchain image.

Guardrails: [pirlruc/guardrails `docker/`](https://github.com/pirlruc/guardrails/tree/1.23.0/docker)
(`DOCKER-*`), pinned at `docs/guardrails/` tag `1.23.0`. Pin this repo by commit SHA (`CI-018`).

## Workflows

| Workflow | Purpose |
|----------|---------|
| `container-lint.yml` | hadolint, shellcheck; optional nested commondevops infra/secrets |
| `container-build.yml` | buildx, structure-test, dive, size gate; GHCR digest handoff (`handoff_package` + `digest`) |
| `container-scan.yml` | Trivy + Syft SBOM + Grype on the **built image** |
| `container-published-rescan.yml` | GHCR probe + `container-scan.yml` for a published registry tag |
| `container-publish.yml` | Multi-arch push to GHCR and Docker Hub; optional cosign + provenance |
| `container-compose-rescan.yml` | Scan the images that Compose files and Dockerfiles use, and verify the signatures of named owners |
| `container-iac.yml` | KICS + `docker compose config` + DOCKER-COMPOSE measurable gates |
| `container-compose-smoke.yml` | `docker compose up --wait`, then remove the project. `stacks` runs that once per line |
| `container-devcontainer.yml` | Devcontainer Dockerfile lint (structure-test stub) |
| `container-handoff-cleanup.yml` | PR-only delete of `ci-run-*` GHCR versions |
| `artifact-sweep.yml` | Scheduled delete of leftover `container-image*` artifacts |

All workflows accept `blocking` (default `false`) using the advisory pattern, and
are callable via `workflow_call` or manual `workflow_dispatch`.

See [docs/workflows.md](docs/workflows.md) for **required caller permissions**
(CI-031 — a reusable workflow cannot escalate beyond the caller's grant).

## Caller example

```yaml
name: Container
on:
  workflow_dispatch:
    inputs:
      blocking:
        type: boolean
        default: false
jobs:
  lint:
    permissions:
      contents: read
      security-events: write
    uses: pirlruc/containerdevops/.github/workflows/container-lint.yml@<sha>
    with:
      dockerfile: Dockerfile
      scripts_ref: <sha>
      blocking: ${{ inputs.blocking }}
    secrets:
      checkout_token: ${{ secrets.COMMONDEVOPS_READ_TOKEN }}
      scripts_token: ${{ secrets.CONTAINERDEVOPS_READ_TOKEN }}
  build:
    permissions:
      contents: read
      packages: write
    uses: pirlruc/containerdevops/.github/workflows/container-build.yml@<sha>
    with:
      context: .
      dockerfile: Dockerfile
      scripts_ref: <sha>
      blocking: ${{ inputs.blocking }}
    secrets:
      scripts_token: ${{ secrets.CONTAINERDEVOPS_READ_TOKEN }}
  scan:
    needs: build
    permissions:
      contents: read
      security-events: write
      packages: read
    uses: pirlruc/containerdevops/.github/workflows/container-scan.yml@<sha>
    with:
      image: ${{ format('ghcr.io/{0}/{1}@{2}', github.repository_owner, needs.build.outputs.handoff_package, needs.build.outputs.digest) }}
      scripts_ref: <sha>
      blocking: ${{ inputs.blocking }}
    secrets:
      scripts_token: ${{ secrets.CONTAINERDEVOPS_READ_TOKEN }}
```

Build jobs need `packages: write` so the ephemeral `ci-run-*` handoff can push
to GHCR. Scan jobs need `packages: read` and a composed GHCR digest ref
(`handoff_package` + `digest` — do not pass `image_ref` when a job secret
equals the repository owner). Publish workflows need `packages: write`,
`id-token: write`, `source_image` from the same composed ref, and Docker Hub
credentials (`DOCKERHUB_USERNAME` / `DOCKERHUB_TOKEN`) when pushing to Docker Hub.
Signing (`sign: true`) is intended for public image publishers. This repository
records `SC-SIGN-001` and `SC-PROV-001` when it does not sign.

The certificate of a signed image names `container-publish.yml` of
containerdevops, not a workflow of the caller. To check the provenance, name
that workflow, with the owner of the containerdevops that you pin:

```bash
gh attestation verify oci://ghcr.io/<owner>/<image>@sha256:<digest> \
  --repo <owner>/<repository> \
  --signer-workflow <owner>/containerdevops/.github/workflows/container-publish.yml
```

## Local parity

Both scanners read operating system and library packages, as `container-build`
does. A repository that scans libraries only in CI sets
`CONTAINER_LOCAL_PKG_TYPES=library`.

```bash
bash scripts/check-container-local.sh --dockerfile Dockerfile --context .
# CI toolchain images:
bash scripts/check-container-local.sh --dockerfile docker/ci-container/Dockerfile.alpine \
  --context docker/ci-container --size-class ci_toolchain
# The Debian variant needs the dockle exemption that ci-container-image.yml passes:
DOCKLE_ACCEPT_FILES=settings.py bash scripts/check-container-local.sh \
  --dockerfile docker/ci-container/Dockerfile --context docker/ci-container \
  --size-class ci_toolchain
```

Tools missing from the host PATH run via digest-pinned images (see the script's
resolution table). No system install required.

## Bootstrap a consumer

```bash
./scripts/sync-container-tooling.sh /path/to/consuming-repo
```

Creates create-once `.github/workflows/ci-container.yml` and seeds scan configs
from `templates/` when missing.

Compile images list the structure-test checks and the overlay-port pattern in
[docs/compile-image.md](docs/compile-image.md).

## Toolchain image

`ghcr.io/pirlruc/ci-container` extends [commondevops `ci-lint`](https://github.com/pirlruc/commondevops)
with dive and container-structure-test.

Consumer docs:

- Docker Hub: [docs/docker-hub.md](docs/docker-hub.md)
- GitHub Packages: [docs/github-packages.md](docs/github-packages.md)

## Layout

| Path | Purpose |
|------|---------|
| `.github/workflows/` | Reusable workflows |
| `scripts/` | Threshold readers, gates, local parity, sync |
| `templates/` | hadolint, trivy, grype, syft, structure-test, kics, thin caller |
| `docs/guardrails/` | Pinned submodule |
| `.github/scaffold/` | Pinned submodule |
| `CHANGELOG.md` | Keep a Changelog (REL-CHG-001) |

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
