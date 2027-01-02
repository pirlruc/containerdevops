# AI agent handoff — containerdevops

## Identity

| Field | Value |
|-------|-------|
| **Folder** | `ops/containerdevops/` |
| **Remote** | <https://github.com/pirlruc/containerdevops> |
| **Branch** | `main`; release **6.28.0** (PR #448, 2027-01-02) is the last one. Guardrails 1.25.3 (`766ecdc1ba800c2e387363c84f0e68f74ece227e`), scaffold 1.25.4 (`dc4d338a0062671ee3e21fb945ca6c7edddd2408`), commondevops **v6.36.1** (`2773fc57e3d6676584008f00a633f1a1950cedda`). |
| **Role** | Reusable GitHub Actions for production container images + IaC + `ci-container` |
| **Type** | CI infrastructure (not an application image) |

## Scope

Owns `.github/workflows/container-{lint,build,scan,publish,iac,devcontainer}.yml`,
`container-published-rescan.yml`, `ci-container-image.yml`, self-CI / security callers,
`scripts/`, `templates/`, and `docker/ci-container/`. Consumers pin
`pirlruc/containerdevops@<sha|tag>`.

Shared infra/secrets/supply-chain forward to
[pirlruc/commondevops](https://github.com/pirlruc/commondevops).

## Pins (2027-01-02)

| Submodule / artifact | Pin |
|----------------------|-----|
| `docs/guardrails` | tag **1.25.3** → `766ecdc1ba800c2e387363c84f0e68f74ece227e` |
| `.github/scaffold` | tag **1.25.4** → `dc4d338a0062671ee3e21fb945ca6c7edddd2408` |
| methodologies (links only; not a submodule) | tag **1.19.0** |
| `ghcr.io/pirlruc/ci-container` (alpine, unsuffixed) | `6.28.0` linux/amd64 `sha256:78c940dd1ec9147fbce7afe5c1f3437ea68386f4c68f6cfd536c1a5b5af5767b`. Index `sha256:ca3630b729b139ca58f3fc85bed89c37275c175cd0c4c3d3e296e4bbc875f3b3` |
| `ghcr.io/pirlruc/ci-container` (debian) | `6.28.0-debian` linux/amd64 `sha256:98bc39527c1ff19b053b5583543d942c513291a9fe2ac25c4e83c8712f99efcc`. Index `sha256:cf84ceb7ca1099989bddc2e4cce1458ade438aa83d32233b424dcf14dfe4328c` |
| commondevops (single pin, CI-034) | tag **v6.36.1** → `2773fc57e3d6676584008f00a633f1a1950cedda`. Move it with `bump_pins.sh` of the ops wave 22 tools, which also re-vendors the suppression checker |
| `CI_BASE` (ci-lint debian, unsuffixed) | `6.36.0` linux/amd64 digest `sha256:d6d41226bf672c4aedc7409378375d4e48d2de0f7d67daccd8a94b295753e7f4`. Also in `container-lint.yml` and `lint-dependabot` |
| `CI_BASE` (ci-lint alpine) | `6.36.0-alpine` linux/amd64 digest `sha256:5c3cfa43e546d8b810bb6b0da7796c982cb4773ffbc9c7b7c548cc61990c3283` |
| `docker/setup-buildx-action` | `4.4.1` → `f87e5991…` |
| `docker/build-push-action` | `7.4.0` → `c3c9e263…` |
| `github/codeql-action/upload-sarif` | `4.39.7` → `536ab0cf…` |
| `docker/login-action` | `4.8.0` → `8aa5831f…` |
| `docker/setup-qemu-action` | `4.4.0` → `99012661…` |
| KICS (`container-iac.yml`) | `checkmarx/kics:v2.2.3-debian` linux/amd64 `sha256:8e8a2958…` (2026-12-04) |
| dive / CST donors | Image: dive from upstream commit `a998451` (2026-11-30), CST `v1.22.1`. Installer and local fallback: dive `v0.13.1`, CST `1.22.1`. Newest releases on 2026-12-23 |
| Release (reusables) | **6.28.0** tagged. A release publishes ci-container only when `docker/ci-container/` changed since the last tag that has an image. |
| Release (ci-container image) | **6.28.0** published by the release run on ci-lint 6.36.0, digests written back (CDO-PIN-020-T4); 6.27.0 was on ci-lint 6.22.0 + Go 1.27.5. Signed on GHCR; rescans verify signatures. Alpine owns the unsuffixed tag. |

## Delivery status

| Phase / epic | Status |
|--------------|--------|
| Phase 1 — CDO-001…CDO-005 | Done |
| CDO-006…CDO-016 | Done |
| CDO-WF-001 — workflow contract / docs drift | Done |
| CDO-SC-001 — install-container-tools hardening | Done |
| CDO-SEC-001 — ignorefile opt-out + verify_command | Done |
| CDO-WF-002 — variant tagging + multi-scan uniqueness | Done (`2.3.0`) |
| CDO-IMG-001 — variant hardening / local parity | Done (`2.4.0`) |
| CDO-IMG-002 — Alpine ci-container | Done (`3.0.0`) |
| CDO-WF-003 — schedule-safe `latest` tag | Done (`3.1.0`) |
| CDO-IMG-003 — donor digest refresh | Done (`3.1.0`; re-confirmed, no donor bumps) |
| CDO-WF-004 — grype/scripts_ref/KICS drift | Done (`3.1.0`) |
| CDO-DOC-001 — workflows.md publish inputs | Done (`3.1.0`) |
| CDO-PIN-001 — guardrails 1.6.0 pin | Done |
| CDO-PIN-018 — guardrails 1.8.0 / scaffold 1.7.0 | Done (landed before 6.0.0) |
| CDO-PIN-019 — Free-plan CI-032 / REL-PUB-004 | Done (recorded, then retired by CDO-ENV-001) |
| CDO-ENV-001 — publish environment input | Done (`6.5.0`) |
| CDO-LOCAL-001 — local scan without GHCR push | Done (`6.0.0`) |
| CDO-IAC-001 — compose env files | Done (`6.3.0`) |
| CDO-SMOKE-001 — compose up --wait | Done (`6.3.0`) |
| CDO-AGE-001 / CDO-STRUCT-001 / CDO-OVL-001 | Done (`6.3.0`, docs + age warning) |
| CDO-EFF-001 — dive efficiency override | Done (`6.14.0`) |
| CDO-CMN-001 — commondevops v6.18.1 + ci-lint 6.18.0 | Done (`6.15.0` / `6.15.1`) |
| CDO-PIPE-002 — per-image pipeline names + `run_infra_lint` | Done (`6.16.0`). The owner deleted the five stale configurations on 2026-12-21 |
| CDO-CONC-002 — working_directory in lint concurrency | Done (`6.16.2`) |
| CDO-DOCKLE-002 — official nginx KEY_SHA512 & python apt-get dist-clean | Done (`6.17.0`) |
| CDO-WF-005 — Go 1.27.5 ci-container rebuild & Compose concurrency_suffix/stacks | Done (`6.17.0`) |
| CDO-LISTALL-001, CDO-LOCALSCAN-001, CDO-SWEEP-001, CDO-IMGGUARD-001 | Done (`6.25.0`). The sweep runs weekly in list mode; a deletion needs `delete: true` and the maintainer's decision |
| CDO-DUPUSER-001, CDO-RESCANPR-001, CDO-SWEEPRO-001 | Done (`6.26.0`). One `ci` entry per variant; the rescan entries use the dockle names of the build, and `check_rescan_parity` keeps them equal; the sweep lists with a read token |

## Tool versions in scripts/install-container-tools.sh

The nine version constants (`HADOLINT_VERSION`, `TRIVY_VERSION`, `SYFT_VERSION`,
`GRYPE_VERSION`, `DIVE_VERSION`, `CST_VERSION`, `COSIGN_VERSION`,
`ACTIONLINT_VERSION`, `SHELLCHECK_VERSION`) live only in that script and are
**not tracked by Dependabot** (CDO-008 covers `github-actions` and `docker` only).
Bump them manually when a release note or CVE advisory warrants an update; each
constant carries an inline release URL and a matching `*_SHA256` digest — refresh
both together.

## Commands

```bash
sh scripts/check-ci-local.sh
# Every reusable from another repository, before a tag. Use the commondevops commit that the workflows pin:
python <commondevops>/scripts/caller_harness.py push --source pirlruc/containerdevops --root . --repository pirlruc/commondevops
bash scripts/registry-sweep-local.sh   # the sweep against a local registry:2
bash scripts/check-container-local.sh \
  --dockerfile docker/ci-container/Dockerfile.alpine \
  --context docker/ci-container \
  --structure-test docker/ci-container/container-structure-test.yml \
  --size-class ci_toolchain \
  --advisory
sh scripts/check-submodule-pins.sh
docker build --build-arg CI_BASE=ci-lint:alpine-local \
  -f docker/ci-container/Dockerfile.alpine \
  -t ci-container:alpine-local docker/ci-container
bash scripts/check-image-size.sh ci-container:alpine-local 2000
# Local gates (prefer host PATH; else Docker):
docker run --rm -v "$PWD:/src:ro" -w /src --entrypoint actionlint ci-lint:alpine-local .github/workflows/*.yml
docker run --rm -v "$PWD:/src:ro" -w /src --entrypoint shellcheck ci-lint:alpine-local scripts/*.sh
python3 .github/scaffold/scripts/issues-sync.py \
  --repo pirlruc/containerdevops --yaml docs/issues.yml --dry-run
```

## Known pitfalls

- **Scan upload and reports:** `upload-scans` runs only while the variable `DEFECTDOJO_URL` is set, and `guardrails-report` sends nothing while `FORSETI_URL` is unset. A new scan job needs an artifact name that the pattern of its `upload-scans` matches.
- **Doc links:** `scripts/lint-doc-links.py` is built by github-scaffold 1.25.4 and the repository does not edit it. ruff 0.17 reports PIE810 in it. `ruff.toml` ignores that rule on that file only, under the CI-067 deviation (review 2027-01-16, CDO-SCAFFOLDLINT-001). Remove both with the scaffold bump that carries GS-MANAGED-001-T1 (CDO-SCAFFOLDLINT-001-T2); if it has not landed by the review date, renew or drop the entry.
- **KICS flags:** KICS reads one value after each `-p` or `-e`. `-p a b` scans only `a`. Give each path its own flag.
- **Syft and Docker Desktop:** Syft reads the image from `DOCKER_HOST`, not from the docker context. With Docker Desktop the image built by `check-container-local.sh` is only in the `desktop-linux` context, so the script passes that endpoint. Docker Desktop also cannot mount `/tmp`; use a folder under the home directory for scratch mounts.
- **Vendor statements:** `scripts/vendor_vex.py` downloads only the statements of the `+dhi` packages in the report. The full repository unpacks to over 3 GB and takes about two minutes. A statement without a version covers every version of a package, so the `+dhi` check is needed.
- **`docker compose up --wait`:** it returns 1 when a one-shot service ends with 0 early, and 0 when one fails late. `scripts/compose_settle.py` reads the states.
- **GNU date:** `date -d ""` is today. Check for an empty value first.
- **Cosign verify:** the verify container does not see the host docker login. The publish job passes the job token. Signature verify runs after sign. Attestation verify runs after the provenance push. The 6.12.0 release signed the digest and failed the in-job verify. 6.12.1 publishes signatures that `verify_signature` can read. Anonymous GHCR pulls of this package return 401.
- **Tag digest:** `docker buildx imagetools create` wraps a single-platform manifest in an index, so a tag and the scanned manifest have different digests. `container-publish` signs both since 6.20.0. The 6.19.0 image has a signature on the `linux/amd64` digest only.
- **Scanner ignore files:** Trivy and Grype read `.trivyignore` and `.grype.yaml` from the working directory without a flag. Leaving the flag out does not disable them, so `scan-image.sh` passes an empty file. Grype rejects `/dev/null` as a config.
- **Security workflow:** `containerdevops-security.yml` runs on Tuesdays and by dispatch only (CI-047). Dispatch it after a release that changes the rescan digests.
- **Tuesday schedule:** The actor re-registration theory is disproven. A cron is late only after 24 hours past the window. Schedules arrive again: the 2026-12-22 run landed and was red on dockle (fixed in 6.26.0), and the artifact sweep ran on 2026-12-20. The 2026-10-27 `startup_failure` was missing `actions: read` on the SARIF jobs. That permission is on the caller now. Do not move the cron to force an event.
- **Call concurrency:** the call-side group names `github.workflow` and `github.ref`. It does not use `github.run_id`. `check_concurrency_groups.py` from commondevops checks that on every pull request.
- **Host tool PATH:** `install-container-tools.sh` installs into `$HOME/.local/bin` and appends that directory to `GITHUB_PATH`. A self-hosted runner does not put `~/.local/bin` on the default PATH, so a later step cannot see hadolint without that append.
- **Release digest append:** `common-release-digests` in commondevops owns this. The local script is gone.
- **`release-digests` `!cancelled()` guard (REL-PUB-005):** GitHub Actions wraps any job `if:` that omits a status function (`always()`, `cancelled()`, `failure()`, `success()`) in an implicit `success() && (...)`, which evaluates to false when any `needs` job is `skipped`. Without `!cancelled() &&`, `container-image-pipeline.yml`'s `release-digests` job is skipped whenever `include_alpine: false` (`publish-alpine` skipped). Also do not pass deprecated `scripts_ref` to `common-release-digests` at v6.18.1 (it runs inline from its `uses:` pin and preserves concurrent per-image sections).
- **Size class:** CI toolchain images pass `size_class: ci_toolchain` so
  `container-build.yml` reads `ci_image_max_size_mb` (2000, DOCKER-PERF-002).
  Do not re-record DOCKER-PERF-001 deviations for ci-container.
- **Efficiency override:** `min_image_efficiency_percent` is `workflow_call`-only. A lower value fails unless the caller's `docs/guardrail-deviations.yml` has a matching DOCKER-PERF-001 entry. `image_max_size_mb` still loosens with no check (follow-up). CI runs the pytest files in the `script-tests` job.
- **Caller permissions:** document in `docs/workflows.md` (CI-031). Build callers
  need `packages: write` (ephemeral GHCR handoff). Missing that → **startup_failure**.
  Scan callers still need `packages: read` and a composed GHCR ref
  `ghcr.io/<owner>/<handoff_package>@<digest>`. Do not pass `image_ref` as a
  docker ref: Actions strips outputs that contain `DOCKERHUB_USERNAME`.
- **Size gate** exports the rootfs on the host (DOCKER-PERF-003). Do not run a shell inside the image. Do not use `docker inspect .Size`.
- **ignorefile contract:** empty falls back to caller `.trivyignore.yaml`; set
  `ignorefile: none` (or `--no-ignorefile` locally) for unfiltered posture scans.
  ci-container's ignorefile lives at `docker/ci-container/.trivyignore.yaml`.
- **Multi-scan uniqueness:** when a caller runs more than one build/scan in a
  workflow, pass distinct `artifact_name`, `results_artifact`, and `sarif_category`
  or artifacts collide and SARIF uploads overwrite each other in code scanning.
  `container-image-pipeline.yml` derives all of these from `inputs.image_name`
  (`image_name` must not end in `-alpine`).
- **Stale Code Scanning configurations:** a renamed SARIF category leaves the old
  one behind with its open alerts. A repository owner deletes it under Security ->
  Code scanning -> Tool status -> Delete configuration, after the new category has
  a default-branch upload. The deletion adds an empty analysis with the old name.
  Do not delete a configuration without owner approval.
- **Variant tags:** `tag_suffix` + `tag_alias_unsuffixed` — the lower-vulnerability
  variant should own unsuffixed tags; others set `tag_alias_unsuffixed: false`.
  Hub Overview sync runs only for the unsuffixed-owning variant.
- **GHA cache scope:** build uses `scope=<artifact_name>`; publish uses
  `scope=publish-<image_name><tag_suffix>` so parallel variants do not thrash.
  `cache-to` is `type=gha,mode=min` (not `mode=max`) and is written **only on
  the default branch** (6.1.0 / CDO-QUOTA-002). Pull and tag runs restore that
  cache. The daily sweep deletes caches on `refs/pull/*` and tag refs. Do
  **not** delete published GHCR/Hub tags, `container-scan-*`, or
  `common-supply-chain-results`.
- **verify_command** must be a simple argv (no shell metacharacters); runs via
  `--entrypoint`, not `bash -lc`.
- **OCI labels:** `docker/metadata-action` defaults to repo name/description. Pass
  `image_title` / `image_description` on publish or the package page leaks the repo
  description. Hub Overview needs `dockerhub_readme` + a Hub token with
  read/write/delete (admin) scope.
- **Hub Overview:** `container-hub-description.yml` and publish use
  `DOCKERHUB_DESCRIPTION_TOKEN` (Read, Write, Delete). The job warns and
  continues when that token is unset, and fails when the token is set and the
  update fails. `DOCKERHUB_TOKEN` stays a push token.
- **ci-container** extends **ci-lint**; publish needs the digest-pinned `CI_BASE`.
- Private consumers pass `scripts_token` + matching `scripts_ref`; `checkout_token` only
  for nested commondevops calls (lint secrets/infra).
- Scan stays on the host runner (`docker load`). Build/publish must not use job `container:`.
- **GHCR rescan:** `container-scan.yml` logs in and `docker pull`s when `image` is a
  `ghcr.io/` ref and no artifact is loaded. Callers must grant `packages: read`.
  A probe job on another runner does not authenticate this job.
- Same-repo reusable calls stay on `uses: ./.github/workflows/…` until actionlint
  ships `$/` support (rhysd/actionlint#732). zizmor `self-repository` is ignored
  in `.github/config/zizmor.yml` for local callers (`ci-container-image`,
  `containerdevops-ci`, `containerdevops-security`, `container-published-rescan`).
- **Dependabot registries:** personal private repos need `registries:` wired to
  Dependabot secrets (`DEPENDABOT_GITHUB_TOKEN`, `DOCKERHUB_*`). Without them,
  updates fail with 401/403 on private submodules and reusable-workflow hosts.
- **Local vs Actions:** nested `workflow_call` composition cannot be exercised with
  `act` (not installed). Prefer `actionlint` + `zizmor` + disposable-container
  install tests before push; composition is verified by the PR run.
  Host dive fallback writes `dive-report.json` in the repo (gitignored); do not
  mount `/tmp` for the JSON on Docker Desktop.
- **Size deviation:** retired. ci-container uses `ci_image_max_size_mb` (2000).
  REL-CHG-001 is closed by root `CHANGELOG.md`. The repository is public, so publish signs. The rescans verify the signatures (`verify_signature: true`).
- **GHCR handoff:** do **not** delete published GHCR/Packages versions. PR
  cleanup may delete a version only when its tags are solely `ci-run-*` and no
  tagged index needs its manifest. After a publish, `latest` is an index over the
  handoff manifest, which itself has no other tag.
- **Schedule event:** `github.event.repository` is empty there. Do not decide
  signing, cache, or branch from it. The pipeline reads the visibility from the API.
- **Handoff refs:** compose scan/publish refs from `handoff_package` + `digest`. A full
  `ghcr.io/<owner>/…` `image_ref` is secret-masked when `DOCKERHUB_USERNAME`
  equals the owner (5.0.1 left callers with an empty `image`).
- **6.0.0 handoff:** `upload_image_artifact` / `image_artifact` are gone. Scan a
  GHCR digest, or set `push_handoff: false` and `scan_local: true` on
  `container-build`. Do not bring the tar back.
- **Dependabot PRs (CI-024):** secret-backed jobs skip on
  `github.event.pull_request.user.login`, not `github.actor`. `pins` and
  `lint-dependabot` are the token-free merge signal. Do not grant Dependabot
  the org PAT. `container-lint` and `container-devcontainer` still hadolint a
  Dependabot pull request by downloading the public archive at the pinned
  `scripts_ref`. The token checkout stays skipped.
- **`latest` on schedule:** `flavor: latest=false` plus explicit
  `type=raw,value=latest`. Alpine (`tag_alias_unsuffixed: true`) owns unsuffixed
  `latest`. Do not reintroduce metadata-action's default `latest=auto`. Callers
  pass `tag_latest` only on non-prerelease **release** events.
- **KICS digest:** `KICS_IMAGE` in `container-iac.yml` is a workflow env pin. Dependabot
  docker watches `/docker/ci-container` only and cannot bump env-var digests. Refresh
  manually (CDO-WF-004-T3). The next check is part of each tool refresh.
- **Donor ignorefile:** `docker/docker` has no fix, and CST `1.22.1` links it. Its
  ignores expire 2027-01-16 (renewed 2027-01-02). dive is built from an upstream commit that dropped the
  module; go back to a release tag when one has the change. The build fails when the
  module returns. The module bumps of both tools are in the Dockerfiles. A full local
  image build needs a GHCR token with `read:packages`.
- **dive scores:** the commit in the image gives other efficiency scores than v0.13.1
  (98.4% instead of 99.9% for one 886 MB image). `container-build` installs v0.13.1.
- **scripts_ref check:** the step "Require an immutable scripts_ref (CI-034)" is copied
  into each job, because it runs before the scripts exist. `test_workflow_steps.py`
  keeps the copies equal and fails when a job has none.

## vcpkg binary cache images

A toolchain image that carries a package manager (cppdevops `ci-cpp-vcpkg`)
is a normal image, not a cache volume baked into the registry. OpenCV and
other heavy ports stay out of the image (DOCKER-PERF-002, `ci_toolchain`
2000 MB). Publish it through the existing lint, build, scan, and publish
workflows:

- Pin the base by digest, with the tag in a Dockerfile comment (DOCKER-BUILD-003).
- Give it its own name (`ci-cpp-vcpkg`), not a tag on the analysis image.
- Reuse the analysis image's `.trivyignore.yaml` only for findings inherited
  from that base. Add a new ignore only with an expiry.
- The binary cache itself is a files directory (`VCPKG_DEFAULT_BINARY_CACHE`):
  a named volume locally, `actions/cache` in GitHub Actions. It is not an OCI
  image and is not published.

## Suggested next work

1. **DOCKER-SEC-001 is due 2027-01-16 (CDO-DOCKERMOD-001-T1), renewed on 2027-01-02 after a rescan.** Only container-structure-test v1.22.1 is left. On 2026-12-31: rescan, then remove the entries, or apply the approved renewal (at most 14 days, all three CVEs, only without a fix). That needs an image release, because the ignore file counts.
2. A release publishes `ci-container` only when `docker/ci-container/` changed since the last tag that has an image, and the ignore file counts (CDO-SCOPE-001, CDO-PUBSAFE-001). Workflow fixes get a tag.
3. A change to a rescan entry or to the build's dockle inputs must keep both equal, or `check_rescan_parity` fails the pull request. After an image release, dispatch `containerdevops-security.yml` with `blocking: true` once.

## Recent history

- 2027-01-02: unreleased follow-up of ops wave 22 (`feature-wave22-followup`): a failed advisory build is an error annotation and starts no scan (CDO-SCANREF-001), NOTICE lists the seeded copies, and CDO-NJORD-001-T6 records the owner rewrite after the transfer. Neither the annotation nor the skipped scans have run on GitHub.
- 2027-01-02: the 6.28.0 `ci-container` digests are written back to the package docs (CDO-PIN-020-T4, CI-062). `cosign verify` of both indexes passed.
- Unreleased 6.28.0 (`feature-wave22`, ops wave 22): Apache-2.0, `runs_on` everywhere, the audit fixes, `sign_private`, `build_secrets`, pins guardrails 1.25.3, scaffold 1.25.4 and commondevops v6.36.1, ci-lint 6.36.0, scan upload to DefectDojo and the deviation report through commondevops (CDO-PIN-020-T3). Dependabot pull request 427 is replaced and can be closed after the merge. None of it has run on GitHub yet.
- 2026-12-23: **6.27.0** (ops wave 21) refuses a branch name as `scripts_ref` in every job, retries the handoff push, runs dockle in the local image check, and builds dive from an upstream commit without `docker/docker`. ci-container is republished.
- 2026-12-22: **6.26.0** (ops wave 16) writes the `ci` user of the Alpine image once, drops the `DKL-LI-0002` exemption, gives the weekly rescan the dockle names of the build (the scheduled run of 2026-12-22 had failed on them), lists registry candidates with a read token, and pins commondevops v6.31.0. ci-container is republished.
- 2026-12-22: **6.25.0** (ops wave 15) adds `container-registry-sweep` (list-only default) and the image guard, runs Grype in the local image check, passes every list entry to KICS, Compose and the platform check, and pins commondevops v6.30.0.
- 2026-12-21: **6.24.1** (ops wave 12) pins commondevops v6.29.0. CI runs the suppression checker of the pin. The files in `scripts/` stay for the local check, because the scaffold runs them. CDO-SWEEP-001 proposes a sweep of old `ci-run-*` versions.
- 2026-12-21: **6.24.0** (ops wave 12) keeps the manifest of a published image during cleanup, signs the scheduled rebuild, compares a release with the last published image, and reports uploads and rescans that did nothing (CDO-PUBSAFE-001). No image was republished.
- 2026-12-21: **6.23.0** (ops wave 11) lists the images of `COPY --from` and `RUN --mount=from`, runs KICS 2.2.3, rescans by release, holds the scripts at 95% coverage, and adds the job `required` and the harness cases. Pins commondevops v6.28.0. The default-branch ruleset requires `required / aggregate`.
- 2026-12-21: **6.22.0** (ops wave 10) adds `container-compose-rescan` (CDO-RESCAN-001) with one image extractor, `scripts/image_refs.py`, and `profile: service`, `build_contexts`, and `build_secrets` on the image pipeline (CDO-PIPE-003). Pins commondevops v6.26.0.
- 2026-12-21: **6.21.0** (ops wave 10) makes gates fail when they check nothing, adds `vendor_vex` for advisory scans (CDO-VEX-001) and `http_checks` for the Compose smoke test (CDO-HEADERS-001), and runs the CI jobs locally from the pinned commondevops. No image was republished.
- 2026-12-21: **6.20.0** (ops wave 8) signs the digest that the published tags resolve to (CDO-SIGN-003), closes gaps in the Compose gates, and makes `ignorefile: none` effective (CDO-GATE-001). No image was republished.
- 2026-12-21: **6.19.1** pins the 6.19.0 `ci-container` digests in the rescans and the package docs (CI-062). The rescan of 6.18.0 failed on mcp 1.29.0 until then, because 6.19.0 deleted that ignore.
- 2026-12-21: **6.19.0** rebuilds `ci-container` on ci-lint 6.22.0, drops the semgrep ignores, and puts Go modules in the library scan (CDO-GOSCAN-001). It pins commondevops v6.22.1.
- 2026-12-21: **6.18.0** (ops wave 7) pins guardrails and scaffold 1.23.0 and commondevops v6.21.0, fixes the concurrency groups of dispatched callers and the skipped needs of the pipeline, prints logs after a failed smoke, and adds dockle to the published rescan. The tag republished `ci-container`, because the renewed ignore file is under `docker/`.
- 2026-12-20: the artifact sweep ran on its schedule (50610960016), the first `schedule` event since 2026-10-30.

- 2026-12-18: **6.17.1** (branch `feature-ci-container-digests-6-17-0`) — `chore(images): write back 6.17.0 ci-container digests` (CI-062, CI-026). Rescans pin `6.17.0` `linux/amd64` digests with `verify_signature: true`; docs updated to `6.17.0`; `CDO-DOCKLE-002` and `CDO-WF-005` marked `done`.
- 2026-12-18: `feature-dockle-upstream-bases` (`6.17.0`, `CDO-DOCKLE-002`, `CDO-WF-005`) — `scripts/dockle-image.sh` accepts `KEY_SHA512` and ignores upstream `DKL-DI-0005` `apt-get dist-clean`; rebuilds `ci-container` on Go 1.27.5, `x/net v0.65.0`, `compress v1.20.5`, and `ci-lint 6.20.0`; pins `commondevops v6.20.1`; adds `concurrency_suffix` to `container-compose-smoke.yml` / `container-iac.yml` and `stacks` to `container-iac.yml`; reconciles `CDO-CONC-002`.
- 2026-12-06: **6.16.0** (branch `feature-pipeline-per-image-names`) — `feat(pipeline): name artifacts and sarif categories per image` (CDO-PIPE-002-T1, CI-042, CI-058). Adds `run_infra_lint` (default `true`) on `container-image-pipeline.yml`, derives build/scan/SARIF names from `inputs.image_name`, includes `inputs.image_name` in `container-publish.yml` call concurrency, and aligns `containerdevops-security.yml` rescan categories (`trivy-{image,posture}-ci-container[-alpine]`). Stale `{debian,alpine}` Code Scanning configurations stay until owner deletion after overlap (CDO-PIPE-002-T2).
- 2026-12-06: **6.15.1** (branch `feature-ci-container-digests-6-15-0`) — `chore(images): write back the 6.15.0 ci-container and 6.18.0 ci-lint digests` (CDO-CMN-001-T4, CI-062). Rescans pin 6.15.0 linux/amd64 digests with `verify_signature: true`; `container-lint.yml`, `lint-dependabot`, and local CI scripts pin ci-lint 6.18.0 (`sha256:32b4fca1…`); Hub/Packages docs update verify examples to GHCR + `container-publish.yml` signer identity; DOCKER-SEC-001 ignores re-triaged with Trivy 0.73.0 against 6.15.0 (stay through 2026-12-19).
- 2026-12-06: **6.15.0** (branch `feature-commondevops-6-18-1`) — `feat(ci): adopt commondevops v6.18.1 and rebase ci-container on ci-lint 6.18.0` (CDO-CMN-001). Single commondevops v6.18.1 pin (CI-034), `!cancelled()` fix and deprecated `scripts_ref` removal on `release-digests` (REL-PUB-005), `check_schedule_liveness` + `check_workflow_policy` on `ops-repo-ci`, `scripts_token` on `container-published-rescan` verify checkout, ci-container rebased on ci-lint 6.18.0 (OpenSSL 3.5.10; republishes on 6.15.0 tag, follow-up patch writes digests back under CI-062).
- 2026-12-06: **6.14.0** — `feat(workflows): add min_image_efficiency_percent override with DOCKER-PERF-001 deviation check` (CDO-EFF-001). Tag does not republish `ci-container`.
- 2026-11-15: `container-iac` and `container-compose-smoke` accept `runs_on`. Default stays `ubuntu-24.04`. Not tagged. Next tag is 6.6.0. No image republish.
- 2026-10-28: **6.3.6** pins commondevops 5.6.2 (`b85f95b`). Job containers use the 5.6.1 linux/amd64 manifests. No GitHub Release, so `ci-container` stays on the 6.3.0 digests. Do not move `6.3.3` through `6.3.5`.
- 2026-10-28: commondevops callers pin 5.5.3 (`c8ab717`). `scripts_ref` matches. Job containers pass the 5.5.0 linux/amd64 manifests (`ci-lint` `4d96a023…`, `ci-supply-chain` Debian `b43eb3a9…`) and do not forward `checkout_token`. That PAT is the registry password and cannot see the package. `github.token` can. Do not move `6.3.3` through `6.3.5`. No image republish.
- 2026-10-27: **6.3.4** on `8d4164a` adds `actions: read` for the nested SARIF upload. **6.3.5** on `c92c83b` also requires `github.workflow` in the dispatch concurrency group. No GitHub Release. Do not move `6.3.3`, `6.3.4`, or `6.3.5`.
- 2026-10-24: **6.3.3** on `416e31ea` (PR 175). Workflow and docs only. Callers pin commondevops `4a7c8c43`. No GitHub Release, so `ci-container` was not republished. Hub pages stay on the 6.3.0 examples. Do not move `6.3.3`.
- 2026-10-23: **6.3.2** — guardrails 1.13.1. Hub Overview push when `docs/docker-hub*.md` changes. Tag only. No GitHub Release.
- 2026-10-23: Hub Overview dispatch for `ci-container`. It does not republish the image.
- 2026-10-23: **6.3.1** — record the published 6.3.0 ci-container digests.
- 2026-10-23: **6.3.0** — guardrails 1.12.0, scaffold 1.10.0, commondevops
  5.4.0. Compose smoke workflow. Age warning 7 days before
  `base_image_max_age_days`. Compile-image structure-test and overlay-port
  notes. dive and container-structure-test rebuilt on Go 1.26.10.
- 2026-10-02: ci-container rebuilds dive and container-structure-test on Go
  1.26.8. Security calls Scorecard and the token audit. commondevops pin
  is `9b2e6212…`.
- 2026-10-02: setuid structure test uses two `find -perm` calls. `sh -c` rejects
  unquoted parentheses.
- 2026-10-02: publish provenance is `mode=max` with SBOM always on.
  Image scans add `--image-config-scanners misconfig,secret`. HEALTHCHECK
  KICS exclusion is per Dockerfile. SC-PROV-001 retired. Not released yet.
- 2026-10-01: **6.1.0** — BuildKit `cache-to` only on the default branch; the
  artifact sweep deletes pull and tag Actions caches. Image is not republished.
- 2026-09-30: **6.0.2** — CI_BASE is ci-lint 5.2.2. Alpine
  `sha256:8acbde10296d715f02174d0825689276fbcb46186c888ecb4ede82b2110a8f1a`,
  debian `sha256:6e0df10282985ac503cee69f869f1784789735713c9c5e5f2d52070280792cd4`.
  **6.0.1** fixed provenance (`attestations: write`). **6.0.3** is tag-only digests.
- 2026-09-30: **6.0.0** — guardrails **1.9.0** / scaffold **1.8.0** / methodologies
  links **1.8.0**. Removed the image-tar handoff. `scan_local` + `push_handoff: false`
  scans without a GHCR write. Trivy scanners default `vuln,secret`. CI-024 uses
  the pull request author. Build-record retention is 1 day. CI-032 and REL-PUB-004
  recorded for the private Free plan.
- 2026-09-30: guardrails **1.8.0** / scaffold **1.7.0** on main before 6.0.0.
- 2026-09-15: **5.0.4** (tag-only) — write 5.0.3 alpine/debian Hub digests
  (`3aeed654…` / `14f26db2…`). Hub `latest` == `5.0.3` alpine.
- 2026-09-15: **5.0.3** — re-pin commondevops 5.1.2, CI_BASE ci-lint 5.1.1,
  scheduled rescan off `ci-container:3.0.0` onto 5.0.0 Hub alpine digest.
- 2026-09-15: Quota sweep — leftover `container-image-*` artifacts deleted.
  BuildKit GHA cache stays `mode=min`. No published GHCR/Hub tag delete.
- 2026-09-15: **5.0.2** — compose GHCR scan/publish refs from `handoff_package` and `digest`. `image_ref` with the owner is secret-masked when Hub username equals `github.repository_owner`.
- 2026-09-14: **5.0.1** — reusable-workflow handoff without `if: always()`
  (still insufficient: owner in `image_ref` is secret-masked).
- 2026-09-14: **5.0.0** — GHCR digest handoff (no default image tar),
  `flavor: latest=false`, CHANGELOG, SC-SIGN-001 / SC-PROV-001, 1-day scan
  artifacts, PR-only `ci-run-*` cleanup, artifact sweep.
- 2026-09-14: Tagged **4.0.0** + GitHub Release (`a29ebe54…`, #114). Callers pin
  `size_class: ci_toolchain` and matching `scripts_ref`.
- 2026-09-14: CDO-PIN-001 — guardrails `1.6.0` + scaffold `1.5.0`; `size_class`
  (DOCKER-PERF-002) retires image-size deviations; fail-closed threshold reader
  (CI-022); collect-then-fail; compose gates; digest-pinned rescan; Dependabot
  codeql-action 4.37.9 + setup-qemu 4.3.0.
- 2026-09-12: Tagged **3.1.0** + GitHub Release. issues-sync closed CDO-WF-003/004, CDO-IMG-003, CDO-DOC-001; created CDO-PIN-001 (#111).
- 2026-09-11: Wave E on `feature-wave-e-workflows` — commondevops `4.1.0`
  (`dcd9ca1c4eb8…`) lockstep `uses:`/`scripts_ref` (CI-034; do not merge PR #82's
  `4.0.0` split pin); setup-buildx `4.3.0` + codeql-action `4.37.8`; schedule-safe
  `latest` (CDO-WF-003); grype `vuln_fail_on_severity`; `PLACEHOLDER_SHA` seed fix;
  KICS Dependabot limitation documented; donor digests re-confirmed (no bumps);
  CDO-PIN-001 filed (guardrails stays `5a7ac83`).
- 2026-09-11: Wave 4 — add `container-published-rescan.yml` (probe + nested
  `container-scan.yml`) merged as `3.0.2` (#86). Same-repo
  `containerdevops-security.yml` calls `./`. Cross-repo callers wait for a
  released SHA.
- 2026-09-11: accepted copilot ai-reviewer findings filed (PR #85). CDO-WF-003
  collision resolved: PR #83 keeps CDO-WF-003; PR #81 is CDO-WF-004.
- 2026-09-11: GHCR login+pull in `container-scan.yml` for registry rescans;
  `packages: read` on scan callers; zizmor `self-repository` ignored until
  actionlint supports `uses: $/…`. Donor ignorefile extended for 2026-09 Go
  stdlib / x/crypto CVEs (actionlint, dive, CST, gitleaks).
- 2026-08-12: CDO-IMG-002 / release `3.0.0` — Alpine `ci-container` owns unsuffixed
  tags; `bases` job for CI_BASE digests; PR build/scan; alpine size gate 900.
  Publish: alpine `sha256:9374acb5…`, debian `sha256:2345c107…`.
- 2026-08-12: CDO-IMG-001 / release `2.4.0` — per-variant GHA cache scopes, Hub
  Overview gating, structure test, ignorefile under `docker/ci-container/`,
  local dive/age gates, DOCKER-PERF-001 deviation.
- 2026-08-12: release `2.3.1` — CI_BASE → ci-lint `3.0.0` (#74), guardrails bump (#75).
- 2026-08-12: #74 re-pin CI_BASE to ci-lint `3.0.0`; #75 bump guardrails past ci-base drop.
- 2026-08-12: CDO-WF-002 / release `2.3.0` — artifact/SARIF uniqueness, variant
  `tag_suffix` contract, fix always-true blocking, drop ci-base comment on
  container-lint.
- 2026-08-12: CDO-WF-001 / CDO-SC-001 / CDO-SEC-001 — scan ignorefile opt-out,
  actionlint tarball + SHA256 installs, dive crash handling, commondevops pin
  `2.0.2`, workflows.md drift fix, verify_command hardening.
- 2026-08-12: wire Dependabot `registries:` for private git + dhi.io.
- 2026-08-12: package metadata overrides + Hub/GHCR doc split (CDO-016); release `2.1.0`.
- 2026-08-11: release `2.0.0` (workflow hygiene, ci-container on ci-lint).

*Last updated: 2027-01-02 — 6.28.0 digests written back; CDO-SCANREF-001 is unreleased.*
