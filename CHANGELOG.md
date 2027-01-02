# Changelog

All notable changes to this repository are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Fixed

- After a failed advisory build (`blocking: false`), `container-image-pipeline` starts no scan on an empty image reference, and `container-build` reports `the build of <image> failed, so nothing was scanned` as an error annotation and fails the build job. Before, the run failed only on the scans' `invalid reference format` (CDO-SCANREF-001).

### Changed

- The package docs and the handoff pin the `ci-container` 6.28.0 digests (CDO-PIN-020-T4, CI-062).

## [6.28.0] - 2027-01-02

Image release: `ci-container` is republished, because `docker/ci-container/` changed.

Callers that move to this release:

- The licence of the repository and the image changes from MIT to Apache-2.0 (CDO-NJORD-001-T1).
- A failed cosign signature, attestation, provenance check or platform check fails the publish job, also with `blocking: false` (CDO-AUDIT22-001-T1).
- An image size limit that is not a whole number fails (CDO-AUDIT22-001-T2).
- `scripts_ref` must be a full commit SHA or a version tag (CDO-AUDIT22-001-T8).
- `container-iac` and `container-compose-smoke` run on a Dependabot pull request (CDO-AUDIT22-001-T7).
- `container-lint` runs its nested checks with ci-lint 6.36.0, so its newer linters can report new findings.
- No reusable asks for a new permission.

### Added

- Apache-2.0 `LICENSE` and `NOTICE`; the image licence label follows (CDO-NJORD-001-T1).
- Every reusable workflow takes `runs_on`, and `container-image-pipeline` passes it on (CI-018, CDO-NJORD-001-T2).
- The toolchain profile accepts an empty `dockerhub_image`. The workflows of this repository leave Docker Hub out without its secrets, or when `DOCKERHUB_PUBLISH` is `false` (REL-PUB-002, CDO-NJORD-001-T3).
- `build_secrets` in `container-publish` and `container-compose-smoke` (CDO-PUBSECRET-001).
- The published rescan lists each ignored vulnerability that has a fixed package, and `fail_on_fixed_ignore` fails on it (CDO-IGNOREFIX-001). It keeps the dockle report as an artifact.
- This repository sends its scan reports to DefectDojo while the variable `DEFECTDOJO_URL` is set (CI-071, CDO-PIN-020-T3). The seeded `guardrails-report.yml` already reports the deviations on a tag, with the Cloudflare pair (REL-PUB-007).

- `container-image-pipeline` has `sign_private`, off by default. With it, a private repository signs with cosign keyless and does not attest. A keyless signature writes the repository name to the public Rekor log. A public repository is signed and attested as before (CDO-PRIVPUB-001).
- `container-publish` has `attest`, on by default: `false` keeps the cosign signature without the GitHub attestation. `container-image-pipeline` has `upload_sarif` and passes it to each scan (CDO-PRIVPUB-001).
- `container-compose-rescan` has `build_args` and passes it to the image list, so a base image that a build argument names is scanned (CDO-AUDIT22-001-T10).

### Fixed

- Every image reference uses a lower-case owner, the guards read the repository of the running workflow, and the signature check accepts the publish workflow of either owner (CDO-OWNERCASE-001, CDO-NJORD-001-T4, CDO-AUDIT22-001-T3).
- Compose counting, image references with build arguments, registry retries, the download cap and the registry token key (CDO-AUDIT22-001-T4, T5, T6).
- The local container check scans operating system packages too (CDO-LOCALOS-001).
- A publish from an organization no longer warns about an artifact storage record. The attest steps do not create one, and there is no input for it (CDO-STORAGEREC-001).

### Changed

- `ruff.toml` ignores PIE810 in the scaffold-built `scripts/lint-doc-links.py` only, under the CI-067 deviation, review 2027-01-16 (CDO-SCAFFOLDLINT-001).
- Every commondevops pin moves from v6.31.0 to **v6.36.1** (`2773fc57e3d6676584008f00a633f1a1950cedda`), with its suppression checker. The self CI checks the vendored copies and `.github/dependabot.yml` (CI-034, CI-070, CDO-PIN-020-T3).
- `ci-container` builds on ci-lint 6.36.0 (debian `sha256:d6d41226...`, alpine `sha256:5c3cfa43...`) with a newer Go builder, and `container-lint` passes the same debian image. `peter-evans/dockerhub-description` moves to v5.0.1.
- guardrails 1.25.3 and github-scaffold 1.25.4 (CDO-PIN-020).
- DOCKER-SEC-001 is renewed to 2027-01-16 for container-structure-test v1.22.1 only. A scan of the 2027-01-01 rebuilds without an ignore file found CVE-2026-41567, CVE-2026-42306 and CVE-2026-92543 in that binary and nothing else; `github.com/docker/docker` still has no fixed release. The entry no longer has a `key`, which guardrails 1.24.0 accepts only with `org_default` and `repo_value` (CDO-DOCKERMOD-001).

## [6.27.0] - 2026-12-23

Image release: `ci-container` is republished, because `docker/ci-container/` changed.

### Changed

- **Every job that checks out `scripts_ref` refuses a branch name.** `container-compose-rescan`, `container-compose-smoke`, `container-devcontainer`, `container-iac`, `container-lint`, `container-published-rescan` and `container-scan` now run the check that `container-build`, `container-publish` and `container-registry-sweep` had. A full commit SHA and a tag of this repository pass. A caller that passes a branch name, or no `scripts_ref` from another repository, now fails before the checkout (CI-034, CDO-REFGUARD-001).
- `ci-container` builds dive from upstream commit `a998451` (2026-11-30), which no longer links `github.com/docker/docker`. The scanner ignores and DOCKER-SEC-001 now cover container-structure-test only. The efficiency score of this dive can differ from v0.13.1, which `container-build` still installs (CDO-DOCKERMOD-001).
- `check-container-local.sh` runs dockle with the script of the build job and fails on a FATAL finding. `DOCKLE_IGNORE` and `DOCKLE_ACCEPT_FILES` take the exemptions (CI-008, CDO-LOCALGATE-001).

### Added

- `container-build` tries the handoff push up to three times, with 15 and 30 seconds between the attempts, and fails after the last one (CI-035, CDO-PUSHRETRY-001).
- `check-container-local.sh` keeps the Trivy database in the volume `containerdevops-local-trivy`, and `CONTAINER_LOCAL_TRIVY_DOCKER_ARGS` adds `docker run` options to the Trivy container (CDO-LOCALTRIVY-001).

### Fixed

- The fallback containers of `check-container-local.sh` get their files through `~/.cache/containerdevops-local`, so a worktree under `/tmp` and a structure-test config outside the repository work with Docker Desktop (CDO-LOCALGATE-001).
- `docs/workflows.md` says that a job token cannot pull a private image through `container-compose-smoke`, and which token can (CDO-SMOKETOKEN-001).

## [6.26.0] - 2026-12-22

Image release: `ci-container` is republished, because `docker/ci-container/` changed.

### Fixed

- The Alpine `ci-container` listed the `ci` user and group twice: BusyBox `id -u 1000` reads 1000 as a name. Both Dockerfiles now look the ids up in `/etc/passwd` and `/etc/group`, the structure test checks one entry each, and the build no longer passes `dockle_ignore: DKL-LI-0002` (CDO-DUPUSER-001).
- The weekly rescan of `ci-container` did not accept `settings.py`, which the build accepts, so the scheduled run of 2026-12-22 failed (CIS-DI-0010 on Debian, DKL-LI-0002 on Alpine). Both rescan entries now use the names of the build, and the self-CI runs commondevops `check_rescan_parity` (CDO-RESCANPR-001, CI-047).

### Changed

- `container-registry-sweep` runs a `list` job with `packages: read` and a `delete` job with `packages: write` that runs only with `delete: true`. The inputs did not change, and the caller still grants `packages: write` (CDO-SWEEPRO-001).
- Pins commondevops v6.31.0.

## [6.25.0] - 2026-12-22

Workflow release: `ci-container` is not republished.

### Added

- `containerdevops-ci` fails a Dependabot pull request that changes `docker/`, through `common-image-guard`. Dependabot gets no secrets, so the image build skipped such a pull request while the required check passed (CDO-IMGGUARD-001).
- `container-registry-sweep`: lists the old `ci-run-*` handoff versions of a GHCR package that no tagged index references, and deletes them only with `delete: true`. A read error stops it before the first deletion. This repository runs it weekly in list mode for `ci-container` from `containerdevops-security.yml` (CI-035, CDO-SWEEP-001).
- `check-container-local.sh` runs Syft and Grype with the commands of the scan job, the pinned versions from `install-container-tools.sh`, the same severity and the same ignore file. Trivy in library mode skips a Python module that a distribution package installed, and Grype reports it. The tools go into `~/.cache/containerdevops-local/tools`. A Syft failure fails the check, also with `--advisory` (CI-008, CI-035, CDO-LOCALSCAN-001).

### Changed

- Pins commondevops v6.30.0.
- DOCKER-SEC-001 covers CVE-2026-92543 (GHSA-7cfq-22r6-qp73), published on 2026-12-22, with the maintainer's approval. `github.com/docker/docker` has no fixed release, and dive v0.13.1 and container-structure-test v1.22.1 link it. Trivy and Grype ignore it for those two binaries only, until the existing review date 2027-01-02. The root `.grype.yaml` returns for this, scoped by package and location.

### Fixed

- `container-iac` scanned only the first KICS path and excluded only the first exclude path. KICS reads one value after each `-p` or `-e`, so a comma list checked one entry. Each entry now gets its own flag (CI-035, CDO-LISTALL-001).
- `container-iac` read `compose_files` and `env_files` only up to the first line break, so a list from a YAML block validated one file. `verify-multiarch.sh` read its platforms the same way. Line breaks now separate entries (CI-035, CDO-LISTALL-001).

## [6.24.1] - 2026-12-21

Workflow release: `ci-container` is not republished.

### Changed

- `container-lint` and `container-image-pipeline` call commondevops v6.29.0.
- The self-CI runs the suppression checker of the pin, so a pull request cannot change its own gate (CI-034, CI-067).

## [6.24.0] - 2026-12-21

Workflow release: `ci-container` is not republished.

### Stricter gates

- `container-published-rescan` with `verify_signature: true` fails when the image cannot be pulled, also when `blocking` is `false` (CI-035, CDO-GATEGAP-001).

### Fixed

- `container-handoff-cleanup` could delete the manifest of a published image when a step after the tag push failed. It now reads every tagged index first (CDO-PUBSAFE-001).
- `container-image-pipeline` published a scheduled rebuild without a signature, because a schedule has no repository in its event. The visibility now comes from the API. The build cache is written on a schedule too (CDO-PUBSAFE-001).
- A release compares `docker/ci-container/` with the last tag that has an image, not with the previous tag (CDO-PUBSAFE-001).
- Two calls of `container-lint` or `container-devcontainer` with different `dockerfiles` cancelled each other (CI-058, CDO-GATEGAP-001).
- Two calls of `container-compose-smoke` in one run used one project name. The job also logs out of the registry at the end (CDO-GATEGAP-001).
- A code scanning upload that fails, and an advisory rescan that checks nothing, now show a warning (CDO-GATEGAP-001).
- `check-container-local.sh` uses the hadolint and Trivy versions of CI (CDO-GATEGAP-001).

### Added

- `release_paths` on `container-image-pipeline`: a release publishes only when one of these paths changed since the last tag that has an image.
- `concurrency_suffix` on `container-lint` and `container-devcontainer`.
- `container-iac`, `container-scan`, and `container-published-rescan` take `upload_sarif`. With `false` they write no code scanning result. The default is `true` (CDO-SARIF-001).

## [6.23.0] - 2026-12-21

Workflow release: `ci-container` is not republished.

### Stricter gates

- `container-compose-rescan` lists the images of `COPY --from` and `RUN --mount=from`, scans them, and fails when one has no digest (DOCKER-SEC-001, CDO-COPYFROM-001).
- `container-iac` runs KICS 2.2.3 (was 2.1.20). A caller can see new findings (CDO-KICS-001).

### Fixed

- Calls of two different reusable workflows with the same inputs cancelled each other, for example `container-lint` and `container-devcontainer` for one Dockerfile (CI-058, CDO-CONCGROUP-001).

### Changed

- Every commondevops caller pins v6.28.0.
- The weekly security run scans the newest published `ci-container` by release and not by a literal digest, and `latest` when the monthly build moved it (CI-029).
- The script tests keep 95% branch coverage and pass ruff (CDO-PYTEST-001).
- The self-CI has one job `required` over all others (CDO-REQUIRED-001).
- `fixtures/harness/cases.yml` has the calls for the caller harness of commondevops (CDO-HARNESS-001).

## [6.22.0] - 2026-12-21

Workflow release: `ci-container` is not republished.

### Added

- `container-compose-rescan` scans every image that Compose files and Dockerfiles use, and can verify the signatures of the images of named owners. One job reads all images (CDO-RESCAN-001, SC-SIGN-002).
- `profile: service` on `container-image-pipeline` publishes one application image. It has no Alpine variant, the size limit of an application, and optional Docker Hub inputs (CDO-PIPE-003).
- `build_args`, `build_contexts`, and the secret `build_secrets` on `container-image-pipeline`, and the last two on `container-build`. A remote or image context without a commit or a digest fails (DOCKER-BUILD-003).

### Changed

- Every commondevops caller pins v6.26.0.
- The weekly security run uses the statements of the image vendor in the posture scans, and keeps one issue open for each deviation that is close to its review date.
- `docs/issues.yml` proposes CDO-DUPUSER-001: the Alpine `ci-container` lists its user twice, and the image build ignores the finding.

## [6.21.0] - 2026-12-21

Workflow release: `ci-container` is not republished. Read **Stricter gates** first. A caller that passed without a check can now fail.

### Stricter gates

- `container-build` and `container-published-rescan` have no dockle exemption by default. `DKL-LI-0002` and `settings.py` were exempt for every caller. An image that needs them passes `dockle_ignore: DKL-LI-0002` and `dockle_accept_files: settings.py` (DOCKER-LINT-005).
- `container-image-pipeline` fails when no variant or both variants write the unsuffixed tag, and when `include_alpine` has no Alpine Dockerfile or description. With `include_alpine: false`, set `debian_tag_suffix: ""` or `unsuffixed_owner: debian`.
- `container-devcontainer` fails when the Dockerfile does not exist. Pass `allow_missing: true` for a repository that has none yet (CI-035).
- `container-iac` fails when `stacks` or `compose_files` hold only blanks or comments, and when a named `kics_config` does not exist.
- `container-compose-smoke` fails when a one-shot service ends with an error after the other services are ready.
- The installer replaces a tool on the runner that is not the pinned release (CI-039).

### Added

- `vendor_vex` on `container-scan`, `container-published-rescan`, and `container-image-pipeline`. An advisory scan can leave out the findings that the vendor of a Docker Hardened Image states as not affected. Each hidden finding is listed. Blocking scans do not change (CDO-VEX-001).
- `http_checks` on `container-compose-smoke` checks the status and the headers of a list of URLs (CDO-HEADERS-001).

### Changed

- Every commondevops caller pins v6.24.1.
- `sh scripts/check-ci-local.sh` runs the jobs of the CI workflow here, and names each job that only GitHub can run (CI-008).
- `scripts/check-ci-docker.sh` is removed. The local run above includes its scans.
- `concurrency_suffix` is also in the artifact name and the SARIF category of `container-iac`.
- codeql-action 4.39.7.

### Fixed

- The base-image age check follows a stage alias, skips `--platform`, and resolves an `ARG` in the final `FROM`. It took the first word after `FROM` as the image (DOCKER-BUILD-006).
- An image without a real build date uses the label `org.opencontainers.image.created`.
- `container-compose-smoke` passes when a one-shot service ends with 0 before the other services are ready.

## [6.20.0] - 2026-12-21

Workflow release: `ci-container` is not republished. The Compose gates and the posture scans can report new findings to a caller.

### Changed

- `check-compose-gates.sh` reads services behind `profiles:`, and rejects a disabled health check, a missing `restart:`, a missing `pids_limit`, and a published port without a host port or bind address. A one-shot service (`restart: "no"`) no longer needs a health check (DOCKER-COMPOSE-002, 006, 007, CDO-GATE-001).
- `container-image-pipeline` runs the secrets and SAST scan once instead of once for each variant. The Alpine build waits for both lint jobs.
- The security workflow of this repository runs on its schedule and by dispatch. The supply-chain scan moved to the CI workflow for pull requests, and the published-image rescans no longer run there (CI-047).

### Fixed

- `container-publish` signs and attests the digest that the published tags resolve to. Only the inner manifest was signed, so `cosign verify` on a tag found no signature. Images from earlier releases stay as they are: verify those by their `linux/amd64` digest (SC-SIGN-001, CDO-SIGN-003).
- `container-publish` verifies its signature against its own workflow identity, not against any workflow of the owner (SC-SIGN-004).
- A second publish of the same image waits instead of cancelling the first between push and signature.
- `ignorefile: none` disables `.trivyignore` and `.grype.yaml`. Both scanners loaded them from the working directory, so a posture scan could hide findings.

## [6.19.1] - 2026-12-21

Digest release: no image or workflow change.

### Changed

- The rescans and the package docs pin the `ci-container` 6.19.0 digests (CI-062). The rescan of 6.18.0 fails on mcp 1.29.0, because 6.19.0 deleted that ignore.

## [6.19.0] - 2026-12-21

Image release: `ci-container` is republished. Grype now sees Go binaries in a library scan, so a caller can see findings that were hidden before.

### Changed

- Every commondevops caller pins v6.22.1, and the lint jobs run in ci-lint 6.22.0. shellcheck 0.12.0 adds SC2337, so a caller of `container-lint` can see new findings.
- Rescans and package docs pin the `ci-container` 6.18.0 digests (CI-062). The scheduled rescans run dockle.
- `ci-container` builds on ci-lint 6.22.0 and Go 1.27.5. semgrep 1.189.0 comes with fixed mcp and wcmatch releases, so the semgrep ignores and `.grype.yaml` are gone. DOCKER-SEC-001 covers only the two `github.com/docker/docker` advisories in dive and container-structure-test, which have no fix (CDO-MCP-001, CDO-DOCKERMOD-001).
- `scripts/install-container-tools.sh` installs hadolint 2.15.1, shellcheck 0.12.0, trivy 0.77.0, syft 1.57.2, and grype 0.122.1.
- dive and container-structure-test in the image report their release version, and their dependency overrides use `-modfile` (SC-TRIAGE-002).

### Fixed

- `scan-image.sh` with `PKG_TYPES=library` puts Go modules in the SBOM, and Grype reads them with their function symbols. Grype did not see Go binaries before. A caller whose image has a vulnerable Go binary can see new findings (CDO-GOSCAN-001).
- The release scope of `ci-container` no longer pipes `git diff` into `grep -q` under `pipefail`. The result depended on timing, so a release could skip the image (shellcheck SC2337).
- `scripts/check-ci-local.sh` uses a host linter only at the pinned version, and runs the image otherwise (CI-008).

## [6.18.0] - 2026-12-21

### Changed

- Renewed the DOCKER-SEC-001 ignores in `docker/ci-container/.trivyignore.yaml` and `.grype.yaml` to 2027-01-02, the 14-day `lint_exception_max_days` limit for a changed suppression line. Upstream still has no fix: `github.com/docker/docker` has no patched release for `CVE-2026-41567` and `CVE-2026-42306`, and `semgrep` 1.190.0 still pins `mcp==1.29.0` (`CVE-2026-115563`). Trivy 0.73.0 passes on both published `6.17.0` variants.
- `docs/guardrails` and `.github/scaffold` are 1.23.0. The sync adds the Claude Code and Antigravity copies of the agent rules.
- Every commondevops caller pins v6.21.0. `scripts/check_suppressions.py` is the current seven-module version, which also reports deleted thresholds, weaker flags and severities, and Sonar and zizmor inline ignores (CI-067).
- `scripts/check-ci-local.sh` runs every gate of the self-CI: script tests, workflow policy, ignore horizon, suppression diff, links, manifest, agent instructions, and image pins. The policy scripts come from commondevops at the CI pin, so this repository no longer keeps copies (CI-008).
- `container-build` and `container-publish` accept a full commit SHA or a tag as `scripts_ref`. A branch name fails, because those jobs hold a write token (CI-034, CDO-WF-007).

### Added

- `container-published-rescan` input `run_dockle` runs dockle on the published image. A FATAL finding fails a blocking rescan (DOCKER-LINT-005, CDO-WF-007-T2).
- `container-compose-smoke` logs in to a private registry when the caller passes `container_token` (CDO-WF-006).
- A failed Compose smoke prints the container state, the health-check output, and the last log lines before cleanup. Every run prints the Docker and Compose versions (CDO-SMOKELOG-001).
- `docs/issues.yml` lists CDO-SMOKELOG-001, CDO-HEADERS-001, and CDO-PIPE-003, which existed only on GitHub.

### Fixed

- Parallel Debian and Alpine calls of `container-lint`, `container-build`, `container-publish`, and `container-devcontainer` no longer cancel each other when the caller was dispatched by hand (CI-058, CDO-WF-006).
- The pipeline and the published rescan name the results that each job accepts. An image is published only when its build and its blocking scan succeeded (CI-071, CDO-WF-007).
- The handoff cleanup waits for the posture scan. It could delete the image while that scan was reading it.
- `verify-image-signature.sh` gives cosign the registry token in a private config file. It was a command argument, which every local process can read.
- `dockle-image.sh` scans an image given by digest, and it prints the reason when dockle cannot scan. dockle cannot read a digest reference from the Docker daemon.
- `gate-aggregate.sh` fails on a cancelled step. It counted as a pass (CI-035).

## [6.17.1] - 2026-12-18

### Changed

- Write back the published `ci-container` **6.17.0** `linux/amd64` digests (Alpine `sha256:a9a5996e…`, Debian `sha256:deba96cf…`) into `containerdevops-security.yml` rescans (`verify_signature: true`), `docs/workflows.md`, `docs/github-packages.md`, `docs/docker-hub.md`, and `docs/ai-agent-handoff.md` (CI-062, CI-026).

## [6.17.0] - 2026-12-18

### Added

- `container-compose-smoke.yml` and `container-iac.yml` accept `concurrency_suffix` (and scope `cancel-in-progress` to `workflow_dispatch`) so parallel callers do not cancel each other (CDO-WF-005-T2, CI-058).
- `container-iac.yml` accepts `stacks` (newline-separated `compose_file` or `compose_file|env_file`) for per-stack `docker compose config` and `check-compose-gates.sh` validation (CDO-WF-005-T2).

### Changed

- `scripts/dockle-image.sh` passes `--accept-key KEY_SHA512` and ignores `DKL-DI-0005` when every alert is the upstream `apt-get dist-clean` pattern, while keeping all other FATAL checks blocking and WARN advisory (CDO-DOCKLE-002-T1, DOCKER-LINT-005).
- `docker/ci-container/Dockerfile` and `Dockerfile.alpine` rebuild `dive` and `container-structure-test` on `dhi.io/golang:1.27-debian13-dev` (Go 1.27.5), `golang.org/x/net@v0.65.0`, `github.com/klauspost/compress@v1.20.5`, and `ci-lint 6.20.0` (CDO-WF-005-T1).
- Re-pin all `pirlruc/commondevops` callers to `v6.20.1` (`b42163fe…`) and `ci-lint` references to `6.20.0` (`2d96d343…`) (CDO-WF-005-T1, CI-034).

## [6.16.2] - 2026-12-16

### Fixed

- Reusable lint and devcontainer workflows include `inputs.working_directory` in the call concurrency group. Two jobs that share a Dockerfile name in different directories no longer cancel each other. The nested infra and secrets jobs use the same pair as `concurrency_suffix`.

## [6.16.1] - 2026-12-15

### Fixed

- `scripts/verify-multiarch.sh` passes `--platform "${p}"` to `container-structure-test test` instead of `DOCKER_DEFAULT_PLATFORM="${p}"`, which CST ignored (defaulting to `linux/amd64` and failing `linux/arm64` verification on `amd64` runners, `DOCKER-TEST-002`).

## [6.16.0] - 2026-12-06

### Added

- `container-image-pipeline.yml` accepts `run_infra_lint` (boolean, default `true`), forwarded to the Debian `lint` job so callers whose own CI already runs `common-infra-lint` can pass `false` (`lint-alpine` stays `false`).

### Changed

- `container-image-pipeline.yml` derives every per-variant `artifact_name`, BuildKit cache scope, `results_artifact`, and `sarif_category` from `inputs.image_name` (`container-image-<image>[-alpine]`, `container-scan-results-<image>[-alpine]`, `container-scan-posture-<image>[-alpine]`, `trivy-image-<image>[-alpine]`, `trivy-posture-<image>[-alpine]`) with no override input (CI-042, CI-058). `image_name` must not end in `-alpine`. The first default-branch build after upgrading starts with a cold BuildKit cache; old `container-image-{debian,alpine}` scopes evict after 7 days unused.
- Ephemeral GHCR handoff tags emitted by `container-build.yml` under the pipeline now follow `ci-run-<run_id>-<image>[-alpine]`.
- `container-publish.yml` call-side concurrency group now includes `inputs.image_name` (`call-<workflow>-<ref>-<image_name>-<tag_suffix>`, CI-058).
- `containerdevops-security.yml` renames the published `ci-container` rescan and posture `sarif_category` values to `trivy-image-ci-container[-alpine]` and `trivy-posture-ci-container[-alpine]` to match the pipeline categories.

### Migration

- Callers whose scheduled rescan or posture `sarif_category` entries are meant to match `container-image-pipeline.yml` must rename them to `trivy-image-<image>[-alpine]` and `trivy-posture-<image>[-alpine]`.
- Old Code Scanning configurations (`trivy-image-{debian,alpine}` and `trivy-posture-{debian,alpine}`) stop receiving uploads and keep any open alerts until a repository owner deletes each stale configuration under **Security -> Code scanning -> Tool status -> Delete configuration**, only after every new category has at least one default-branch upload.

## [6.15.1] - 2026-12-06

### Changed

- Write back the published `ci-container` **6.15.0** `linux/amd64` digests (Alpine `sha256:264d8b87…`, Debian `sha256:2af6a1f0…`) into `containerdevops-security.yml` rescans (with `verify_signature: true`), `docs/workflows.md`, `docs/github-packages.md`, `docs/docker-hub.md`, and `docs/ai-agent-handoff.md` (CI-062, CI-026). This patch does not touch `docker/ci-container/`, so tagging it does not republish `ci-container`.
- Update `ci-lint` pins in `container-lint.yml`, `containerdevops-ci.yml` (`lint-dependabot`), `scripts/check-ci-local.sh`, and `scripts/check-ci-docker.sh` to **6.18.0** Debian `linux/amd64` (`sha256:32b4fca1…`).
- Update `docs/github-packages.md` and `docs/docker-hub.md` pull/verify examples to use `ghcr.io/` refs with the `container-publish.yml` signer identity regexp and note that signatures live on GHCR (DOC-PUB-001, SC-SIGN-002).
- Re-triaged the DOCKER-SEC-001 ignores in `docker/ci-container/.trivyignore.yaml` on 2026-12-06 with Trivy 0.73.0 against both `6.15.0` variants: `CVE-2026-41567` and `CVE-2026-42306` (`github.com/docker/docker` v27.1.1/v28.0.4 in `container-structure-test` and `dive`, no fixed release) and `CVE-2026-115563` (`mcp` 1.29.0 pinned by `semgrep`, Debian only) are still present, so the ignores stay with their `2026-12-19` expiry.

## [6.15.0] - 2026-12-06

### Changed

- Every commondevops caller and literal `scripts_ref` / `commondevops_ref` pins **v6.18.1** (`ec89d06dd7e22d3908717804a2fa2fe3d029bd31`, CI-034). `containerdevops-security.yml` sets `container_scripts_ref` to `58b3c3ce7ba9c21222ee482530bc4329eb222084` (`6.14.0`) to match the `container-published-rescan` pin inside `devops-security-orchestrator` v6.18.1.
- `containerdevops-ci.yml` enables `check_schedule_liveness` and `check_workflow_policy` on `ops-repo-ci` (CI-025, CI-058).
- `ci-container` rebases on `ci-lint` **6.18.0** linux/amd64 digests (Debian `sha256:32b4fca1…`, Alpine `sha256:5968a067…`, both carrying OpenSSL 3.5.10, CI-026). This tag republishes `ci-container` because `docker/ci-container/` changed since `6.14.0`.
- `container-image-pipeline.yml` marks `commondevops_ref` optional and deprecated (kept for backwards compatibility until the next major release).

### Fixed

- `container-image-pipeline.yml` `release-digests` stops passing deprecated `scripts_ref` to `common-release-digests` (v6.18.1 runs inline and preserves concurrent per-image sections) and prefixes its `if:` with `!cancelled() &&` so Debian-only pipelines (`include_alpine: false`, where `publish-alpine` is skipped) still write release digests (REL-PUB-005).
- `container-published-rescan.yml` passes `token: ${{ secrets.scripts_token || github.token }}` to the `verify` job's scripts checkout so signature verification works when called against a private repository.

## [6.14.0] - 2026-12-06

### Added

- `container-build` and `container-image-pipeline` take `min_image_efficiency_percent`. Empty uses the vendored dive floor; a lower value requires a matching unexpired DOCKER-PERF-001 deviation in the caller repo and prints a warning (CI-067).
- This tag does not republish ci-container.

## [6.13.0] - 2026-12-05

### Changed

- A release publishes ci-container only when `docker/ci-container/` changed since the previous tag. A workflow-only tag skips the image jobs and writes the skip to the job summary (CI-034, REL-PUB-005). This tag does not republish the image; 6.12.1 stays the published ci-container.
- This tag carries the pipeline, security, and self-CI changes listed below, which were on `main` without a tag.

- Local CI and the pins job run the call-side concurrency check (CI-058).
- Self-CI runs the ignore-horizon check against the pinned pack (DOCKER-SEC-001).
- Scaffold verify uses the vendored issue-sync script and does not clone github-scaffold.

- The scheduled security workflow calls `devops-security-orchestrator` at commondevops v6.17.1. KICS stays in this repository. Published ci-container rescans still verify the cosign 3.1.6 signature. No tag.

- `container-image-pipeline` can skip Alpine and can give the unsuffixed tag to Debian. Defaults stay Alpine-owned unsuffixed tags, so ci-container is unchanged.

- The scheduled rescan reads the published 6.12.1 linux/amd64 digests and verifies the cosign 3.1.6 signature. No tag: a tag would publish the image again.

## [6.12.1] - 2026-12-05

### Fixed

- Publish passes the job token into the cosign verify container. Signature verify runs after sign. Attestation verify runs after the provenance push (SC-SIGN-002, SC-PROV-001). The 6.12.0 release publish signed the digest and then failed the in-job verify.

## [6.12.0] - 2026-12-05

### Changed

- Cosign sign and verify both use 3.1.6. Publish signs the digest once and verifies it in the same job. Attestation verify uses the SLSA v1 predicate.
- Call-side concurrency groups include the caller ref (CI-058).
- Tool downloads retry transport failures (CI-054).
- ci-container builds on the current golang donor and ci-lint 6.10.1 debian.
- `ci-container-image` calls `container-image-pipeline`, which writes release digests through commondevops.
- Callers pin commondevops v6.16.1. The security workflow uses `common-security-aggregate`. Posture scans stay advisory.
- The scheduled rescan reads the published 6.11.0 linux/amd64 digests.

## [6.11.0] - 2026-12-05

### Added

- dockle runs on the loaded image. FATAL fails the build. WARN does not.
- `container-published-rescan` can verify a keyless signature and an SLSA provenance attestation.
- Self-CI calls `ops-repo-ci`, the suppression diff, and CodeQL for GitHub Actions.

### Changed

- Guardrails 1.19.1 and github-scaffold 1.18.0. Callers pin commondevops v6.15.0.
- Reusable concurrency groups no longer include `github.run_id`.
- The security aggregate includes the Debian rescan. Scheduled minutes moved by one so GitHub re-registers the workflow actor.
- Dockerfile comments name the ci-lint 6.8.0 digests they pin.

## [6.10.0] - 2026-11-24

### Added

- `container-compose-smoke` accepts `stacks`. Each line is a compose file, or a compose file and an env file separated by `|`. Stacks start one after another with `--wait`. `compose_files` stays the single-project path.

## [6.9.0] - 2026-11-24

### Changed

- The size gate measures the rootfs with `docker export` on the host. It does not run a shell inside the image (DOCKER-PERF-003). A runtime with no shell still has to pass the gate.

## [6.8.1] - 2026-11-24

### Fixed

- The scheduled rescan reads the published 6.8.0 digests. 6.8.0 was still scanning 6.7.0.
- The blocking rescan uses `trivy-image-alpine` and `trivy-image-debian`, the same categories the image workflow uploads, so a default-branch run can close those alerts.

### Changed

- `ci-container` builds on ci-lint 6.8.0. Self-CI job containers use the 6.8.0 ci-lint and ci-supply-chain digests.
- `docs/guardrails` is 1.17.1 and `.github/scaffold` is 1.14.2.

## [6.8.0] - 2026-11-24

### Fixed

- The scheduled rescan reads the published 6.7.0 digests. It was still scanning 6.4.0.
- Weekly posture rescans upload `trivy-posture-alpine` and `trivy-posture-debian` on the default branch. A release upload uses the tag ref and cannot close those alerts.

### Changed

- `docker/login-action` is 4.8.0 and `github/codeql-action/upload-sarif` is 4.39.3.
- The semgrep mcp deviation cites CDO-MCP-001. CDO-SEC-001 stays the ignorefile opt-out.

## [6.7.0] - 2026-11-23

### Fixed

- `container-hub-description` no longer treats a caller's push event as `pirlruc/ci-container`. Callers were overwriting that Docker Hub overview with their own page. The push trigger now lives only in this repo's `hub-description.yml`.
- `install-container-tools.sh` appends `$HOME/.local/bin` to `GITHUB_PATH`, so a later step on a self-hosted runner can run hadolint.
- Dependabot pull requests fetch the public script archive at `scripts_ref`. Their token cannot check out this repository, and hadolint was failing before it ran.
- The Debian image scan ignores CVE-2026-115563 without a path filter. Trivy reports that advisory as package metadata, and a `**/mcp/**` glob never matched.

### Added

- `container-lint` forwards `container_username` and `container_token` into the nested ci-lint jobs (CDO-GHCR-001).
- `container-build` sets `org.opencontainers.image.documentation` and `org.opencontainers.image.url` when the caller passes them. A later retag cannot add those labels.
- `scripts/check-ci-docker.sh` runs zizmor, yamllint, and gitleaks in the pinned ci-lint image.

### Changed

- Nested commondevops workflows pin v6.7.0. `common-doc-verify` runs the doc-hygiene check.
- `docs/guardrails` is 1.17.0 and `.github/scaffold` is 1.14.0.
- Artifact sweep calls the commondevops reusable. Release digest append strips a leading `v` from image tags, matching commondevops.

## [6.6.1] - 2026-11-21

### Fixed

- IaC and Compose smoke use separate call concurrency groups, so one call no longer cancels the other.
- Structure tests run on the platform under test. A distroless rootfs is measured without a shell.
- Host-installed tools stay on `PATH`.

### Changed

- Toolchain images pin public index digests. The devcontainer check can choose its runner.

## [6.6.0] - 2026-11-15

### Added

- `container-iac` and `container-compose-smoke` accept `runs_on`, a JSON value for `runs-on`. The default stays `ubuntu-24.04`.

## [6.5.0] - 2026-11-07

### Added

- `container-publish` takes an optional `environment` input. The image workflow passes `release` only on a release event. Schedule and workflow_dispatch stay on repository secrets.

### Changed

- CI-032 and REL-PUB-004 are retired. The default-branch ruleset already requires the token-free checks, and the tag ruleset already blocks rewrite.
- Final `ci-container` Debian stage uses the ci-lint 6.0.0 linux/amd64 manifest. dive and container-structure-test rebuild on the current Go 1.27 digest.
- Action pins: docker/login-action 4.7.0, upload-artifact 7.0.2, download-artifact 8.0.2, codeql-action/upload-sarif 4.39.1.

## [6.4.0] - 2026-11-07

### Added

- `templates/ci-container-publish.yml` is the GHCR publish caller. `github.token` is the push credential when the job grants `packages: write`.
- `scripts/check-ci-local.sh` is the host-first local CI entry.
- Dependabot has a `gitsubmodule` entry outside the group.
- Security runs on pull requests and pushes, with one aggregate check (CI-044).
- A release that publishes `ci-container` appends the index and platform digests to the Release body.

### Changed

- Final `ci-container` stages use a literal ci-lint 5.6.1 digest. dive and container-structure-test rebuild on Go 1.27 with docker/cli 29.2.1.
- `docs/guardrails` is 1.15.0. `.github/scaffold` is 1.12.0.
- commondevops callers pin 6.0.1. Doc verify runs shfmt and markdownlint.
- Callers no longer pass `DEPENDABOT_GITHUB_TOKEN` as `checkout_token`.

## [6.3.6] - 2026-10-28

### Fixed

- Dependabot pull requests run scaffold and doc verify. Those jobs pass
  `DEPENDABOT_GITHUB_TOKEN` as `checkout_token`. Actions runs pass
  `COMMONDEVOPS_READ_TOKEN`.
- Vulnerability reports go to the GitHub security advisory form.

### Changed

- commondevops callers pin tag 5.6.2
  (`b85f95bbac8ba7d82eb90d1d84d1b8d1e8590a12`). `scripts_ref` matches.
  Job containers use the 5.6.1 linux/amd64 manifests. ci-lint Debian
  `sha256:f9001c4c8726f72107545094237d4fc0592baca023cfa299a532634666d88111`.
  ci-lint Alpine
  `sha256:207ab77b5ced7d067cb03f7ad6a135a30cf60dfc4a0ed417f61589a7f3d48fc0`.
  ci-supply-chain Debian
  `sha256:dc83deb4465d5989a03b14ccabef46c3f3426231048b962c69b8e434a7200d48`.
  Tags `6.3.3` through `6.3.5` stay put. No image republish.

## [6.3.5] - 2026-10-27

### Fixed

- A called reusable no longer joins the dispatch concurrency group just
  because the caller was `workflow_dispatch`. Sibling jobs were cancelling
  each other. Direct dispatch of the reusable still cancels its own
  previous run.

## [6.3.4] - 2026-10-27

### Fixed

- Scheduled security and published-image rescan grant `actions: read`.
  The SARIF upload job requests that scope, and GitHub rejects the
  caller at startup when the grant is missing.
- Self-CI zizmor loads `.github/config/zizmor.yml`, so the
  `self-repository` ignore applies.

### Changed

- SARIF upload is its own job. Scan and IaC jobs no longer hold
  `security-events: write`. IaC artifacts keep one day.
- Advisory scan-posture jobs scan `os,library` with ignores off.
- Pin github-scaffold **1.10.2** (`c8eddcfb`). OCI description annotations
  were already written on the index and the manifest.
- commondevops callers pin 5.4.4 (`4a7c8c43`).

## [6.3.2] - 2026-10-23

### Changed

- Pin guardrails **1.13.1** (`1945211a`). No Kotlin consumer. Existing
  caller SHAs are unchanged.
- `container-hub-description.yml` updates the `pirlruc/ci-container` Overview
  on a push to `main` when `docs/docker-hub*.md` changes. It does not run
  on `release` and does not rebuild the image.

## [6.3.1] - 2026-10-23

### Changed

- Record the published 6.3.0 ci-container digests. Alpine still owns the
  unsuffixed tag.
- The scheduled token audit passes `GUARDRAILS_READ_TOKEN` and
  `COMMONDEVOPS_READ_TOKEN`. It does not pass a Scorecard token.

## [6.3.0] - 2026-10-23

### Added

- `container-compose-smoke.yml` runs `docker compose up --wait` and removes
  the project. Heavy stacks stay opt-in.
- Compile-image notes: minimum structure-test checks and empty vcpkg overlay
  ports. See `docs/compile-image.md`.
- Base-image age check warns 7 days before `base_image_max_age_days`.

### Changed

- Pin guardrails **1.12.0** and github-scaffold **1.10.0**.
- Callers pin commondevops **5.4.0**.
- ci-container rebuilds dive and container-structure-test on Go 1.26.10.
- `CI_BASE` is ci-lint 5.4.0 for Debian and Alpine.

## [6.2.1] - 2026-10-02

### Changed

- Record the published 6.2.0 ci-container digests. Alpine still owns the
  unsuffixed tag.
- Pin guardrails **1.10.0**.

## [6.2.0] - 2026-10-02

### Changed

- Publish always attaches BuildKit provenance (`mode=max`) and an SBOM.
  `actions/attest-build-provenance` still runs only when `sign` is true.
  SC-PROV-001 is retired.
- Image scans pass `--image-config-scanners misconfig,secret`.
- Reusable workflows set a concurrency group. Dispatch cancels an older
  dispatch. Parallel variant calls in one run do not cancel each other.
- The hadolint template no longer ignores DL3008. The HEALTHCHECK KICS
  query is disabled on the ci-container Dockerfiles, not for the whole tree.
- ci-container clears setuid and setgid bits before the structure test.
- Structure-test template and ci-container assert no setuid or setgid files.
  The check uses two `find -perm` calls so `sh -c` does not need grouping.
- ci-container rebuilds dive v0.13.1 and container-structure-test v1.22.1
  on DHI Go 1.26.8. The ignore file keeps only the module findings those
  tags still have, each with `expired_at: 2026-11-01`.
- Security calls commondevops Scorecard (advisory) and the PAT expiry audit.
  Callers pin commondevops **5.3.0**
  (`803bfe60ff30d5bbcefe7fe6e38070999a66531d`).
- `CI_BASE` is ci-lint **5.3.0**. Debian owns the unsuffixed ci-lint tag.
  Alpine ci-lint is `5.3.0-alpine`. ci-container still publishes Alpine as
  the unsuffixed tag.

## [6.1.0] - 2026-10-01

### Changed

- Build and publish write the BuildKit GHA cache only on the default branch.
  Pull request and tag runs still restore that cache (CI-004).
- The artifact sweep also deletes Actions caches on pull-request and tag refs.
  It still does not delete GHCR packages, `container-scan-*`, or
  `common-supply-chain-results`. Tag only. No GitHub Release, so the image is
  not republished.

## [6.0.9] - 2026-10-01

### Changed

- Pin `github/codeql-action/upload-sarif` to 4.38.2. Tag only. No GitHub
  Release, so the image is not republished.

## [6.0.8] - 2026-10-01

### Changed

- Write 6.0.7 alpine and debian digests into Hub and Packages pages. Tag only.
  No GitHub Release, so the image is not republished.

## [6.0.7] - 2026-10-01

### Changed

- `CI_BASE` is ci-lint **5.2.4**. That Debian base ships OpenSSL `deb13u3`,
  and the Alpine base keeps the refreshed gitleaks donor.
- The ci-container Dockerfiles no longer say ci-lint 5.1.1 still vendors
  PyJWT 2.13.0. ci-lint 5.2.x already installs PyJWT 2.14.0 and urllib3 2.8.0.

## [6.0.6] - 2026-09-30

### Changed

- Write 6.0.5 alpine and debian digests into Hub and Packages pages. Tag only.
  No GitHub Release, so the image is not republished.

## [6.0.5] - 2026-09-30

### Changed

- `CI_BASE` is ci-lint **5.2.2**. The Alpine base has no HIGH or CRITICAL OS
  findings. Debian openssl HIGH remains in the newest DHI digest.

## [6.0.4] - 2026-09-30

### Changed

- Hub, Packages, and workflow examples cite ci-container 6.0.2. Tag only.
  No GitHub Release, so the image is not republished.

## [6.0.3] - 2026-09-30

### Changed

- Write 6.0.2 alpine and debian digests into Hub and Packages pages. Tag only.
  No GitHub Release, so the image is not republished.

## [6.0.2] - 2026-09-30

### Changed

- `CI_BASE` is ci-lint **5.2.0** alpine and debian digests.
- Nested commondevops pin is **5.2.0**
  (`202582e7aab49d2f7c9d4bd9a6ec5e319d0c95b3`).

## [6.0.1] - 2026-09-30

### Fixed

- Publish requests `attestations: write`. The 6.0.0 release push reached the
  registry and then failed to persist the public-repo provenance attestation.

## [6.0.0] - 2026-09-30

### Breaking

- Removed `upload_image_artifact` and `image_artifact`. Scan a GHCR digest, or
  set `push_handoff: false` and `scan_local: true` on `container-build` to scan
  a local tag without a registry write (CDO-LOCAL-001).

### Added

- `container-lint` and `container-devcontainer` accept a newline-separated
  `dockerfiles` list. Hadolint still uses `hadolint_failure_threshold`.
- `container-scan` input `scanners` defaults to `vuln,secret` (DOCKER-SEC-005).
- Token-free `lint-dependabot` job (actionlint, shellcheck, hadolint, zizmor)
  so a Dependabot pull request is not only the `pins` job.
- Deviations CI-032 and REL-PUB-004 (CDO-PIN-019). The repository is going
  private again; branch protection and tag Environments are not available then.

### Changed

- `docs/guardrails` tag **1.9.0** (`16a2c95c…`); `.github/scaffold` tag **1.8.0**
  (`ac9059fd…`). Decision links cite methodologies **1.8.0**.
- CI-024 skips use `github.event.pull_request.user.login`, not `github.actor`.
  `push` stays on `main` (not `dependabot/**`).
- `FROM ${ARG}` bases are age-checked. `BUILD_ARGS` overrides the Dockerfile default.
- Handoff cleanup fails on API errors other than 404. `ci-run-*` tags are
  deleted on any run that did not publish, not only pull requests.
- Build-record retention is 1 day. The artifact sweep also deletes `*.dockerbuild`.
- Dependabot action bumps: setup-buildx 4.4.1, build-push 7.4.0, setup-qemu 4.4.0,
  codeql-action upload-sarif 4.38.1.

## [5.0.4] - 2026-09-15

### Changed

- Write 5.0.3 alpine/debian Hub digests into published rescan, Hub/Packages,
  and handoff. No GitHub Release (does not republish images).

## [5.0.3] - 2026-09-15

### Changed

- Nested [commondevops](https://github.com/pirlruc/commondevops) pin is **5.1.2**
  (`b3c462bed0de4f6475e6be7875c4ababd831acc6`).
- `CI_BASE` is ci-lint **5.1.1** alpine/debian Hub digests.
- Scheduled rescan pins `ci-container:5.0.0@sha256:0d4328a0…` (was 3.0.0).
  Hub / Packages target **5.0.3**; 5.0.4 writes the republished digests.

## [5.0.2] - 2026-09-15

### Fixed

- Actions skips reusable-workflow outputs that contain a secret substring.
  `image_ref=ghcr.io/<owner>/pkg@sha256:…` was dropped when `DOCKERHUB_USERNAME`
  equalled the owner, so cross-repo scan got an empty `image`. Callers must
  compose `ghcr.io/${{ github.repository_owner }}/<handoff_package>@<digest>`.
  `image_ref` is now `<pkg>@sha256:…` (no owner).

## [5.0.1] - 2026-09-14

### Fixed

- Reusable-workflow `image_ref` / `digest` outputs were empty for callers when
  the handoff step used `if: always()`. Scan then received a blank `image`.
  Handoff now runs on a successful build without `always()`, and always emits
  a `ghcr.io/owner/pkg@sha256:…` ref.

## [5.0.0] - 2026-09-14

MAJOR: GHCR digest handoff replaces the image-tar artifact; `latest` no longer races.

### Breaking

- `container-build.yml` no longer uploads `image.tar` by default. Callers must
  grant `packages: write` on the build job (CI-031) and pass
  `image: ${{ needs.build.outputs.image_ref }}` into `container-scan.yml`.
  The `image_artifact` download path remains for one major as an opt-in
  (`upload_image_artifact: true`).
- `container-publish.yml` retags the scanned digest when `source_image` is set
  (scan == ship). Dockerfile rebuild is `rebuild: true` or empty `source_image`.
- Nested commondevops pin is **5.0.0** (`bcddb5db…`). Consumers that pin this
  release transitively get that commondevops SHA.

### Fixed

- `docker/metadata-action` now sets `flavor: latest=false` so only the explicit
  `type=raw,value=latest` rules apply. Alpine owns unsuffixed `latest`.
- Build `gate-aggregate` includes `steps.build.outcome`.
- Published rescan fails closed when `blocking: true` and the image is not pullable.

### Added

- Job outputs `image_ref`, `digest`, `handoff_tag`, `handoff_package`.
- `container-handoff-cleanup.yml` deletes PR-only `ci-run-*` package versions
  (never versions that also carry release tags).
- Scheduled `artifact-sweep.yml` deletes leftover `container-image*` artifacts.
- Root CHANGELOG (REL-CHG-001).

### Changed

- Local dive fallback writes `dive-report.json` in the repo (gitignored) so
  Docker Desktop can mount it.
- Syft uses language catalogers (not Python-only) when `pkg_types: library`,
  omitting golang/binary so Grype does not fail on donor Go stdlib already
  ignored in Trivy.
- Alpine image lint runs secrets scan.

## [4.0.0] - 2026-09-14

See GitHub Release notes for 4.0.0 (guardrails 1.6.0, `size_class`, Alpine default).
