# Workflows reference

All workflows: `workflow_call` + `workflow_dispatch`, `blocking` default `false`.
Finding steps collect then fail via `scripts/gate-aggregate.sh` (`ADVISORY` when
`blocking` is false). Missing thresholds or required tools fail closed regardless
of `blocking` (CI-022 / CI-035).

## Shared inputs

| Input | Default | Meaning |
|-------|---------|---------|
| `blocking` | `false` | When true, gate failures fail the job |

## Shared secrets (private callers)

| Secret | Required | Meaning |
|--------|----------|---------|
| `scripts_token` | When caller ≠ this repo and this repo is private | Token with `contents:read` on `pirlruc/containerdevops` for sparse-checkout of `scripts/` |
| `checkout_token` | Nested commondevops calls from private repos | Passed through to commondevops reusables (`contents:read` on `pirlruc/commondevops`) |

## Shared inputs (cross-repo callers)

| Input | Required | Meaning |
|-------|----------|---------|
| `scripts_ref` | Cross-repo callers | Commit SHA or tag matching the `uses: …@pin` (CI-034). `container-build` and `container-publish` reject a branch name. Same-repo `workflow_dispatch` falls back to `github.sha`. Do **not** use `github.workflow_sha` (that is the caller’s workflow). Empty `scripts_ref` on a cross-repo caller fails closed. |
| `runs_on` | No | JSON value for `runs-on` on every reusable workflow, with the default `"ubuntu-24.04"`. A JSON array selects a self-hosted runner. `container-image-pipeline` passes it to each workflow that it calls, `common-release-digests` included. |

Reusable jobs sparse-checkout this repository into `_containerdevops` for
`scripts/` (install helpers + vendored `docker.profile.thresholds.yml`).
The caller’s `GITHUB_TOKEN` cannot read a different private repository, so
private consumers must pass `scripts_token`. Same-repo `workflow_dispatch`
falls back to `github.token`. A Dependabot pull request has no Actions
secret and its token cannot read another repository, so `container-lint`,
`container-devcontainer`, `container-iac` and `container-compose-smoke`
download the public archive at the pinned `scripts_ref` instead. That ref must
be a full commit SHA. Those checks run on a Dependabot pull request. Only the
SARIF upload and the private registry login are skipped, so a Compose stack
that needs a private image or a secret fails there.

Thresholds are vendored under `scripts/` because `docs/guardrails` is a private
submodule and is not available from nested checkout. Keep the vendored file in
sync with the guardrails docker pack.

## Required caller permissions (CI-031)

A reusable workflow **cannot escalate** beyond the permissions the caller job
grants. Callers must mirror (or exceed) the callee job’s `permissions:` block
or the run fails at startup before any step runs.

| Workflow | Caller job must grant |
|----------|----------------------|
| `container-lint.yml` | `contents: read`; add `security-events: write` when `run_secrets_scan: true` |
| `container-build.yml` | `contents: read`, `packages: write` |
| `container-scan.yml` | `contents: read`, `actions: read`, `security-events: write`, `packages: read` |
| `container-published-rescan.yml` | `contents: read`, `actions: read`, `security-events: write`, `packages: read` |
| `container-publish.yml` | `contents: read`, `packages: write`, `id-token: write`, `attestations: write` |
| `container-compose-rescan.yml` | `contents: read`, `packages: read`, `actions: read`, `security-events: write` |
| `container-image-pipeline.yml` | `contents: write`, `packages: write`, `actions: read`, `security-events: write`, `id-token: write`, `attestations: write` |
| `container-iac.yml` | `contents: read`, `actions: read`, `security-events: write` |
| `container-compose-smoke.yml` | `contents: read` |
| `container-devcontainer.yml` | `contents: read` |
| `container-registry-sweep.yml` | `packages: write` (also in list mode: GitHub checks every job when the caller starts). The `list` job runs with `packages: read`; only the `delete` job, which runs with `delete: true`, holds write |

## container-lint.yml

| Input | Default |
|-------|---------|
| `dockerfile` | `Dockerfile` (used when `dockerfiles` is empty) |
| `dockerfiles` | `""` (newline-separated list; replaces `dockerfile`) |
| `working_directory` | `.` |
| `shell_scripts` | `""` |
| `scripts_ref` | `""` |
| `runner_image` | `""` (host install when empty) |
| `run_infra_lint` | `true` |
| `run_secrets_scan` | `true` |
| `container_username` | `""` (registry login for a package owned by another account) |
| `concurrency_suffix` | `""` (distinguishes parallel calls in one run) |
| `blocking` | `false` |

Nested commondevops pin: keep `uses:` and `scripts_ref` in lockstep (currently
tag **v6.36.1**, `2773fc57e3d6676584008f00a633f1a1950cedda`). dockle runs after
the image loads. A published rescan can verify the signature when
`verify_signature` is true.

## container-build.yml

| Input | Default |
|-------|---------|
| `context` | `.` |
| `dockerfile` | `Dockerfile` |
| `image_name` | `containerdevops-ci:local` |
| `build_contexts` | `""`. Named contexts, one `name=source` per line. An image needs a digest, and a remote Git repository needs `#<commit>` (DOCKER-BUILD-003) |
| `image_title` | `""` (OCI title; empty uses `image_name`) |
| `image_description` | `""` (OCI description; empty uses `image_name`) |
| `image_documentation` | `""` (OCI documentation URL; set at build time) |
| `image_url` | `""` (OCI url; set at build time) |
| `structure_test_config` | `container-structure-test.yml` |
| `platforms` | `linux/amd64` |
| `scripts_ref` | `""` |
| `blocking` | `false` |
| `artifact_name` | `container-image` (cache scope + ephemeral tag suffix) |
| `push_handoff` | `true` (set `false` to skip the GHCR `ci-run-*` push) |
| `scan_local` | `false` (scan the loaded image in this job; no registry write) |
| `scanners` | `vuln,secret` (only when `scan_local` is true) |
| `handoff_package` | `""` (GHCR name; default is `image_name` before colon) |
| `size_class` | `application` |
| `image_max_size_mb` | `""` (override; empty reads the vendored key for `size_class`) |
| `min_image_efficiency_percent` | `""` (empty reads the vendored floor; a lower value needs a matching DOCKER-PERF-001 entry in the caller's `docs/guardrail-deviations.yml`) |

The secret `build_secrets` holds BuildKit secrets, one `id=value` per line. A
`RUN` reads one with `--mount=type=secret,id=<id>`, and it is not in a layer. Do
not pass a secret as a build argument (DOCKER-SEC-005).

Outputs: `digest` (`sha256:…`), `handoff_tag`, `handoff_package`, and
`image_ref` (`<pkg>@sha256:…` — **no** registry/owner).

After local load + CST/size/dive, the job pushes
`ghcr.io/<owner>/<handoff_package>:ci-run-<run_id>-<suffix>` and exports
those outputs. **Do not pass `needs.build.outputs.image_ref` as a docker
ref.** If `DOCKERHUB_USERNAME` equals `github.repository_owner`, Actions
drops any output that contains the owner (`Skip output since it may
contain secret`) and scan receives `""`. Compose on the caller:

```yaml
image: ${{ format('ghcr.io/{0}/{1}@{2}', github.repository_owner, needs.build.outputs.handoff_package, needs.build.outputs.digest) }}
```

`blocking: false` keeps gate findings advisory, not a failed build. A build
that fails leaves the outputs empty, writes `the build of <image> failed, so
nothing was scanned` as an error annotation and fails the job. A caller that
runs a scan job with `always()` gives it `needs.build.outputs.digest != ''` in
its condition, as the image pipeline does.

An owner can have capital letters, and a registry accepts lower case only. Each
job converts the owner: the hand-off push, `container-scan` for a `ghcr.io`
reference, `container-publish` for `github_owner` and `source_image`, the
pipeline, the cleanup and the sweep. A caller composes the reference as above.

**6.0.0 removed** `upload_image_artifact` and `image_artifact`. There is no image tar.
Unpublished images set `push_handoff: false` and `scan_local: true` on this
workflow. `container-scan` still accepts a local tag, but only when that tag
is already loaded on the same runner.

`size_class` selects the size floor (DOCKER-PERF-002): `application` reads
`image_max_size_mb` (300); `ci_toolchain` reads `ci_image_max_size_mb` (2000).
Pass `size_class: ci_toolchain` for `ci-lint` / `ci-container` / `ci-cpp` images.
`workflow_dispatch` is capped at 10 inputs — `size_class` is `workflow_call`-only;
dispatch callers can still pass `image_max_size_mb`.

Optional secrets: `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` — when set, the job
logs in to **`dhi.io`** before Buildx so Community Docker Hardened Image `FROM`
lines can pull. Pass the same Hub credentials used for Docker Hub publish.
Optional secret `ghcr_token` — PAT with `read:packages` when pulling a private
GHCR base (otherwise `github.token` when Actions package access is granted).

Optional input: `dhi_login` (default false) — when true, log in to dhi.io using
those secrets. Do not use `secrets` in `if:` on reusable workflows.

Optional OCI label inputs: `image_title` (defaults to `image_name`),
`image_description` (defaults to `image_name`). Prefer image-specific text —
do not pass the repository description.

**BuildKit GHA cache:** `cache-from` / `cache-to` use `type=gha,mode=min` with
`scope=<artifact_name>` so parallel variant builds do not thrash a shared cache.
`cache-to` is written only when the run ref is the default branch. Pull request
and tag runs restore that cache and do not create a per-ref copy (CI-004).

**Size gate:** `scripts/check-image-size.sh` measures the image rootfs on the
host with `docker export` and a tar size sum (DOCKER-PERF-003). No shell runs
inside the image. This is store-independent (unlike `docker image inspect
.Size`, which reports uncompressed size on classic Docker Engine / GHA runners
but a compressed value under containerd image-store hosts). Tune
`image_max_size_mb` / `ci_image_max_size_mb` against this measurement.

**Efficiency override:** `min_image_efficiency_percent` is `workflow_call`-only
(`workflow_dispatch` is capped at 10 inputs). A stricter (higher) value needs
no record. A lower value requires a matching DOCKER-PERF-001 entry in the
caller's `docs/guardrail-deviations.yml`, prints a DOCKER-PERF-001 warning, and
fails once `review` is past. `container-image-pipeline.yml` passes it to both
variants.

**Base image age (DOCKER-BUILD-006):** this job runs
`scripts/check-base-image-age.sh` on the final-stage `FROM` before the image
is published. `base_image_max_age_days` is 30. The script warns when the base
is within 7 days of that threshold and fails this build job when the age
exceeds it. Publish is a later job. The monthly image rebuild runs the same
gate. The warning is the signal to bump the digest while a newer base exists.
When the vendor has not published a newer digest, the warning stays a warning
until the threshold day.

A stage alias, `--platform`, and an `ARG` in the final `FROM` are resolved. An
image from a reproducible build has no real build date, so the check reads the
label `org.opencontainers.image.created`, and fails when that is missing too. A
final `scratch` stage has no base to check.

**dockle (DOCKER-LINT-005):** no exemption applies by default. An image passes
its own with `dockle_ignore` (space-separated checkpoint codes) and
`dockle_accept_files` (file names that are not credentials). Write the reason
next to the input.

A compile image's structure test has a minimum set of checks. See
[docs/compile-image.md](compile-image.md).

## container-scan.yml

| Input | Default |
|-------|---------|
| `image` | required (GHCR ref is pulled; any other ref is a local tag) |
| `scanners` | `vuln,secret` (DOCKER-SEC-005) |
| `pkg_types` | `os,library` |
| `ignorefile` | `""` |
| `blocking` | `false` |
| `scripts_ref` | `""` |
| `concurrency_suffix` | `""` (distinguishes parallel calls in one run) |
| `results_artifact` | `container-scan-results` |
| `sarif_category` | `trivy-image` |
| `vendor_vex` | `false` (advisory scans only, see below) |
| `upload_sarif` | `true`. Set `false` without code scanning |

Callers should compose the GHCR digest ref from `handoff_package` + `digest`
(see container-build.yml above). A ref that does not start with `ghcr.io/` is
scanned as a local tag and is not pulled. `image_artifact` was removed in 6.0.0.

A missing `vuln_fail_on_severity` key fails closed (CI-022) before Trivy/Grype
run — it does not degrade to CRITICAL-only.

Callers scanning a **registry** ref (`ghcr.io/...`) must grant `packages: read`.
The scan job logs in to GHCR and `docker pull`s on the same runner — a preceding
probe job's login does not carry over. Optional secret `ghcr_token` (PAT with
`read:packages`) when `github.token` cannot pull; otherwise `github.token`.
Local tags skip login.

`ignorefile` contract:

| Value | Behaviour |
|-------|-----------|
| path to a file | Use that ignorefile (`--ignorefile <path>`) |
| empty (`""`) | Fall back to caller-workspace `.trivyignore.yaml` or `.trivyignore` when present |
| `none` | Disable all ignorefiles (for advisory posture scans that must not suppress findings). Trivy and Grype get an empty file, because both load `.trivyignore` and `.grype.yaml` from the working directory on their own. No other `.grype.yaml` setting applies either |

Local parity: `bash scripts/check-container-local.sh --no-ignorefile` mirrors
`ignorefile: none`. The script also runs dockle as the build does; pass the same
exemptions in `DOCKLE_IGNORE` and `DOCKLE_ACCEPT_FILES`. When Trivy runs in its
container, it keeps the database in the volume `containerdevops-local-trivy`
(remove it with `docker volume rm containerdevops-local-trivy`), and
`CONTAINER_LOCAL_TRIVY_DOCKER_ARGS` adds `docker run` options to that container
only, for example `--network host` when the default network cannot resolve the
database mirror.

When a caller runs multiple scans in one workflow (blocking + posture, or distro
variants), pass distinct `results_artifact` and `sarif_category` values so
artifact downloads and code-scanning uploads do not collide or overwrite.

### Vendor statements in an advisory scan

Docker Hardened Images rebuild distribution packages with a `+dhi` version and
publish OpenVEX statements for them. With `vendor_vex: true` the Trivy result
leaves out a finding when the package has a `+dhi` version and the vendor states
that it is not affected. A scan with this input must pass `blocking: false` and
`ignorefile: none`, or the job fails. The blocking scan never uses statements.

- Each hidden finding is in the job log, and in `hidden.json` in the results artifact with the justification.
- When the statements are not available, or when the filter hides anything else, the job warns and reports the unfiltered result.
- Grype does not use the statements.

## container-published-rescan.yml

Probe a registry tag (GHCR login + `docker pull`) then, when the image is
present, call `container-scan.yml` on the same `image`. When `blocking: true`
and the image is not pullable, the probe **fails closed**. When advisory, the
scan job is skipped.

Same-repo callers use `uses: ./.github/workflows/container-published-rescan.yml`.
Cross-repo callers pin a SHA **after this workflow is on the default branch**
and pass matching `scripts_ref`. Do not pin a SHA that only exists on an
unreleased branch from another private repo.

| Input | Default |
|-------|---------|
| `image` | required |
| `ignorefile` | `""` |
| `pkg_types` | `os,library` |
| `blocking` | `false` |
| `scripts_ref` | `""` (must match `uses:` pin; forwarded to `container-scan.yml`) |
| `results_artifact` | `container-scan-results` |
| `sarif_category` | `trivy-image` |
| `fail_on_fixed_ignore` | `false` (warn). The run lists each vulnerability of the Trivy ignore file with its fixed version when there is one, and each one that the image no longer has. `true` fails on a fix. |
| `verify_signature` | `false` (verify keyless cosign signature and SLSA provenance) |
| `certificate_identity_regexp` | `""` (defaults to `^https://github.com/<owner>/`) |
| `run_dockle` | `false` (run dockle on the published image; a FATAL finding fails when `blocking` is true, WARN is printed). The JSON report is the artifact `<results_artifact>-dockle`, file `dockle.json`. |
| `dockle_ignore`, `dockle_accept_files` | `""` (exemptions of this image, see container-build.yml) |
| `vendor_vex` | `false` (forwarded to `container-scan.yml`) |
| `upload_sarif` | `true` (forwarded to `container-scan.yml`) |

An image that cannot be pulled fails the call when `blocking` or
`verify_signature` is true. Otherwise the run has a warning.

Secrets: `ghcr_token`, `scripts_token` (both optional; forwarded to
`container-scan.yml`, and `scripts_token` is also passed to the `verify` job's
scripts checkout). The caller job must grant `packages: read` and
`actions: read`. The nested scan uploads SARIF, and GitHub rejects the
call at startup when `actions: read` is missing.

`containerdevops-security.yml` invokes this reusable via commondevops
`devops-security-orchestrator.yml` (**v6.36.1**) with `release_image`. It scans
the newest release of `ghcr.io/pirlruc/ci-container`, or `latest` when a scheduled
build moved it (CI-029). Callers pin a released SHA of this file and
pass matching `scripts_ref` (or `container_scripts_ref` matching the
orchestrator's `uses:` pin under CI-034).

## container-compose-rescan.yml

Scans every image that the Compose files and Dockerfiles of a repository use,
and can verify the signatures of the images of named owners. One job reads all
images, so a catalog of many images needs one runner. Call it on a schedule, and
on a change of those files.

| Input | Default |
|-------|---------|
| `compose_files` | `""`. One file per line. An environment file goes after a bar: `compose.yml\|sample.env` |
| `dockerfiles` | `""`. One file per line. The image of every `FROM` line, `COPY --from`, and `RUN --mount=from` counts |
| `build_args` | `""`. `KEY=value` per line, for an image that a build argument names in a Dockerfile, see container-build.yml |
| `run_scan` | `true`. Trivy, Syft, and Grype at `vuln_fail_on_severity` (DOCKER-SEC-001) |
| `pkg_types`, `ignorefile` | `os,library`, `""` (see container-scan.yml) |
| `upload_sarif`, `sarif_category` | `false`, `trivy-compose` |
| `verify_prefixes` | `""`. Space-separated, such as `ghcr.io/<owner>` |
| `certificate_identity_regexp` | `""`. Required with `verify_prefixes`. Name the workflow and not only the owner (SC-SIGN-004) |
| `verify_attestation` | `true`. Also the SLSA provenance (SC-PROV-001) |
| `allow_no_match` | `false`. Accept that no image is below `verify_prefixes` |
| `timeout_minutes` | `60` |
| `blocking` | `true` |
| `concurrency_suffix`, `scripts_ref` | `""` |

- Services of every Compose profile count. A service with `build` has no
  registry image to scan, so name its Dockerfile.
- An image without a digest fails, and so does a list without an image (CI-035).
- All images are checked before the job fails.
- The results of each image are in the artifact `compose-rescan-results`. The
  Trivy results of all images are one SARIF run.
- With `run_scan: false` the workflow only verifies signatures. That run is
  short enough for a pull request.
- `ghcr_token` reads private images of another owner. `DOCKERHUB_USERNAME` and
  `DOCKERHUB_TOKEN` also log in to `dhi.io`.

## container-publish.yml

| Input | Default |
|-------|---------|
| `image_name` | required |
| `source_image` | `""` (`ghcr.io/…@sha256:…` from build; empty rebuilds from Dockerfile) |
| `rebuild` | `false` (set true to ignore `source_image` and rebuild) |
| `dockerhub_image` | `""` (set to `namespace/name` to push Hub) |
| `platforms` | `linux/amd64,linux/arm64` |
| `sign` | `false` |
| `attest` | `true` (with `sign`: GitHub provenance attestation and its check; `false` keeps the cosign signature) |
| `tag_latest` | `false` (needed on **release** refs; `push`/`schedule`/`workflow_dispatch` on `main` enable `latest` without this) |
| `verify_platforms` | `true` (DOCKER-TEST-002 multi-arch verify after push) |
| `verify_command` | `/bin/true` (simple argv only — no shell metacharacters) |
| `structure_test_config` | `""` (optional CST config for per-platform verify; empty skips CST) |
| `image_title` | `""` (override OCI title; empty keeps metadata-action default) |
| `image_description` | `""` (override OCI description; consumer-facing, max 512 chars) |
| `image_documentation` | `""` (override OCI documentation URL) |
| `image_url` | `""` (override OCI url) |
| `image_vendor` | `""` (override OCI vendor) |
| `dockerhub_readme` | `""` (path in caller checkout pushed as Hub Overview) |
| `dockerhub_short_description` | `""` (Hub short description when readme is set) |
| `tag_suffix` | `""` (e.g. `-alpine`, `-debian`; empty = legacy unsuffixed tags only) |
| `tag_alias_unsuffixed` | `true` (when `tag_suffix` is set, also publish the unsuffixed tag set) |
| `environment` | `""` (pass `release` only when `github.event_name == 'release'`) |

`docker/metadata-action` uses `flavor: latest=false` so only explicit
`type=raw,value=latest` rules apply. Alpine owns unsuffixed `latest`.

When `source_image` is set and `rebuild` is false, publish **retags** that
digest onto GHCR/Hub (`docker buildx imagetools create`). That is the default
for `ci-container-image.yml` so the scanned digest is what ships.

### Variant tagging contract

Callers that publish two distro variants of the same `image_name` pass a
distinct `tag_suffix` per publish job (e.g. `-alpine`, `-debian`). Set
`tag_alias_unsuffixed: true` on the **lower-vulnerability** variant so it owns
the unsuffixed tags (`{{version}}`, `latest`, …). Set
`tag_alias_unsuffixed: false` on the other variant so it only publishes the
suffixed tags. Empty `tag_suffix` preserves the pre-variant behaviour (unsuffixed
tags only).

**Hub Overview sync:** when both `dockerhub_image` and `dockerhub_readme` are
set, the Overview is pushed only for the variant that owns unsuffixed tags
(`tag_suffix` empty, or `tag_alias_unsuffixed: true`). Other variants should
still pass the same `dockerhub_readme` path for documentation, but the sync
step is skipped so parallel publishes do not race on the Hub description.

**BuildKit GHA cache:** publish uses `scope=publish-<image_name><tag_suffix>` so
variant jobs keep separate caches.

**Concurrency (CI-058):** the call-side concurrency group includes
`inputs.image_name` (`call-<workflow>-<ref>-<image_name>-<tag_suffix>`) so
concurrent publishes of different images in one caller workflow do not cancel
each other. A second publish of the same image waits: a cancelled one could
leave a pushed tag without a signature.

**Signatures (SC-SIGN-001, SC-PROV-001):** with `sign: true`, the job signs and
attests two digests on GHCR: the scanned manifest, and the index that the tags
resolve to. A retag creates that index, so its digest differs. `cosign verify`
then works on a tag and on both digests. The certificate identity is
`container-publish.yml` of this repository, not a workflow of the caller. The
check accepts that workflow under `pirlruc` and under `NjordLabs`, and binds the
repository of the run. The job summary prints the command for the provenance:
`gh attestation verify oci://<image>@<digest> --repo <caller owner/repo>
--signer-workflow <owner>/containerdevops/.github/workflows/container-publish.yml`,
where `<owner>` is the owner of the containerdevops that the caller pins.
A failed sign, attest or verify step fails the job, whatever `blocking` is, and
so does a failed platform check when `verify_platforms` is true. `blocking` of
`container-publish.yml` covers the build step only.
Images published before 6.20.0 have a signature on the manifest digest only.
Docker Hub copies have none.

**`latest` tag:** the reusable enables `latest` when `tag_latest` is true **or**
when `github.ref_name == main` on `push`, `schedule`, or `workflow_dispatch`.
Do not key this on the event's default-branch field — that payload is empty on
`schedule`, so monthly CI-027 rebuilds would silently skip `latest`. Callers
pass `tag_latest: true` only on non-prerelease **release** events (tag refs are
not branch refs). Date tags (`YYYYMMDD`) still require the explicit input.

Secrets: `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` when Hub enabled **or** when
the Dockerfile pulls from `dhi.io`. Optional `ghcr_token` for private GHCR
pulls. The publish job logs in to `dhi.io` only when `dhi_login` is true
(in addition to GHCR / Hub push logins). Permissions: `packages: write`,
`id-token: write` and `attestations: write` (provenance via
`actions/attest-build-provenance` when `sign` and `attest` are true). The
attestation API is not available to a private repository on the Free plan, so
pass `attest: false` there. The image is still signed with cosign. A keyless
signature writes the repository name and the workflow to a public transparency
log, so a repository whose name is confidential keeps `sign: false`. A rescan
with `verify_signature: true` also needs the attestation, so leave that off for
an image without one.

When `dockerhub_image` and `dockerhub_readme` are both set (and the variant
owns unsuffixed tags), the job pushes the readme as the Docker Hub Overview
after the image push. That call uses `DOCKERHUB_DESCRIPTION_TOKEN`, which
needs Read, Write, and Delete. `DOCKERHUB_TOKEN` stays a push token. If the
description token is unset, the job warns and does not update the Overview.
When the token is set, a failed Overview update fails the job.

`container-hub-description.yml` pushes the same Overview without building an
image. It needs `contents: read` plus those two Hub secrets. A push to `main`
that changes `docs/docker-hub*.md` updates the `pirlruc/ci-container` Overview.
`workflow_call` and `workflow_dispatch` still take the image and readme inputs.
This workflow does not run on `release`: a release republishes `ci-container`
(and syncs its Overview) only when `docker/ci-container/` changed since the
last tag that has an image, while Overview-only edits already sync on push to `main`.

## container-image-pipeline.yml

Orchestrates lint, build, scan (blocking library + advisory posture), publish,
ephemeral handoff cleanup, and the `common-release-digests` write-back
(REL-PUB-005) for one- or two-variant images (`include_alpine`, default `true`).

### Notable inputs

| Input | Default | Meaning |
|-------|---------|---------|
| `profile` | `toolchain` | `service` publishes one image, see below. |
| `build_args`, `build_contexts`, secret `build_secrets` | `""` | Forwarded to both builds, see container-build.yml. |
| `image_name` | required | GHCR package name. Also names the build cache scope, scan artifacts, and SARIF categories. Must not end in `-alpine`. |
| `run_infra_lint` | `true` | Run `common-infra-lint` in the Debian `lint` job. Pass `false` when the caller's own CI already runs it. `lint-alpine` stays `false`. |
| `unsuffixed_owner`, `debian_tag_suffix` | `alpine`, `-debian` | Exactly one variant must write the unsuffixed tag, or the first job fails. For one Debian image, set `include_alpine: false` and `debian_tag_suffix: ""`. |
| `dockle_ignore`, `dockle_accept_files` | `""` | Exemptions of this image, see container-build.yml. |
| `upload_sarif` | `true` | Passed to each scan. `false` for a repository without code scanning. |
| `sign_private` | `false` | Sign the images of a private repository, without an attestation. It writes the repository name to the public Rekor log, see Signature below. |
| `release_paths` | `""` | Paths of the image, one per line. A release publishes only when one of them changed since the last tag that has every variant in the registry. Empty publishes on every release. |
| `vendor_vex` | `false` | Use the statements of the image vendor in the two advisory posture scans, see container-scan.yml. |

### Signature

The images of a public repository are signed and attested. The visibility comes
from the API, because a `schedule` event has no `github.event.repository`. A
direct caller of `container-publish.yml` that runs on a schedule cannot use that
field for `sign`.

A private or internal repository is not signed unless the caller passes
`sign_private: true`. A keyless signature writes the repository name and the
workflow to the public Rekor transparency log, and the entry stays there. With
`sign_private`, the job signs with cosign and checks the signature. It does not
attest. A rescan of that image leaves the attestation check off:
`verify_signature: true` of container-published-rescan.yml needs both, and
container-compose-rescan.yml takes `verify_attestation: false`.

### One service image

`profile: service` publishes the image of an application, with the same scan,
signature, provenance, and digest steps.

- There is no Alpine variant and no tag suffix.
- The size limit is the one of an application (DOCKER-PERF-001).
- The three `dockerhub_*` inputs are optional in both profiles. Without
  `dockerhub_image`, the image goes to GHCR only. A `toolchain` that names
  `dockerhub_image` also needs the readme and the short description.

```yaml
jobs:
  image:
    uses: pirlruc/containerdevops/.github/workflows/container-image-pipeline.yml@<sha>
    with:
      scripts_ref: <sha>
      profile: service
      image_name: my-service
      description: What the service does
      documentation_url: https://github.com/<owner>/<repo>
      build_contexts: |
        assets=./assets
    secrets:
      build_secrets: |
        download_token=${{ secrets.DOWNLOAD_TOKEN }}
```

### Per-image artifact, cache, and SARIF names

Every per-variant name is derived from `inputs.image_name` (no override input)
so callers running multiple image pipelines do not overwrite each other's
BuildKit cache scopes, upload artifacts, concurrency groups (CI-058), or Code
Scanning categories (CI-042). Names follow the Dockerfile variant (Debian vs
Alpine), not `unsuffixed_owner`.

| Job / field | Pre-6.16.0 name | 6.16.0+ name |
|-------------|-----------------|--------------|
| `build` `artifact_name` (and cache scope) | `container-image-debian` | `container-image-<image_name>` |
| `build-alpine` `artifact_name` (and cache scope) | `container-image-alpine` | `container-image-<image_name>-alpine` |
| `build` / `build-alpine` handoff tag | `ci-run-<run_id>-debian` / `ci-run-<run_id>-alpine` | `ci-run-<run_id>-<image_name>` / `ci-run-<run_id>-<image_name>-alpine` |
| `scan` `results_artifact` | `container-scan-results-debian` | `container-scan-results-<image_name>` |
| `scan` `sarif_category` | `trivy-image-debian` | `trivy-image-<image_name>` |
| `scan-alpine` `results_artifact` | `container-scan-results-alpine` | `container-scan-results-<image_name>-alpine` |
| `scan-alpine` `sarif_category` | `trivy-image-alpine` | `trivy-image-<image_name>-alpine` |
| `scan-posture` `results_artifact` | `container-scan-posture-debian` | `container-scan-posture-<image_name>` |
| `scan-posture` `sarif_category` | `trivy-posture-debian` | `trivy-posture-<image_name>` |
| `scan-posture-alpine` `results_artifact` | `container-scan-posture-alpine` | `container-scan-posture-<image_name>-alpine` |
| `scan-posture-alpine` `sarif_category` | `trivy-posture-alpine` | `trivy-posture-<image_name>-alpine` |

**Stale Code Scanning configurations:** after upgrading to 6.16.0, the old
categories `trivy-image-{debian,alpine}` and `trivy-posture-{debian,alpine}`
stop receiving uploads. Their open alerts remain until a repository owner
deletes each stale configuration in **Security -> Code scanning -> Tool status
-> Delete configuration**, and only after every new category has at least one
default-branch upload. Callers whose scheduled rescans are meant to match the
pipeline must rename their `sarif_category` values to match the table above.

### Release digests

- `release-digests` calls `pirlruc/commondevops/.github/workflows/common-release-digests.yml`
  at the commondevops version of this repository. It runs inline from its `uses:` pin and preserves
  concurrent per-image digest sections; callers must **not** pass `scripts_ref`
  (deprecated and ignored with a warning).
- `commondevops_ref` on `container-image-pipeline.yml` is deprecated, optional
  (default `""`), and ignored; it remains for backwards compatibility until the
  next major release.
- `release-digests` prefixes its `if:` expression with `!cancelled() &&` so
  Debian-only pipelines (`include_alpine: false`, where `publish-alpine` is
  skipped) still write digests instead of being skipped by GitHub Actions'
  implicit `success()` wrapper.

## container-compose-smoke.yml

| Input | Default |
|-------|---------|
| `compose_files` | `""` (required unless `stacks` is set) |
| `stacks` | `""`. One stack per line: `compose_file` or `compose_file\|env_file` |
| `env_files` | `""` |
| `http_checks` | `""` (one check per line, see below) |
| `project_name` | `compose-smoke-<run_id>-<concurrency_suffix>` |
| `blocking` | `false` |
| `scripts_ref` | `""` |
| `concurrency_suffix` | `""` (distinguishes parallel calls in one run) |
| `container_registry` | `ghcr.io` |
| `container_username` | `""` (uses `github.actor`) |

Secrets: `scripts_token`, and `container_token` for a stack with private
images. With `container_token` the job logs in to `container_registry` before
it starts the stack. The token needs `read:packages`.

`build_secrets` holds lines of `id=value` for an image that the stack builds.
Each line becomes the variable `id` of the Compose process, so the id is a
variable name. The Compose file declares it and the `Dockerfile` mounts it, so
the value stays out of the image:

```yaml
services:
  app:
    build: {context: ., secrets: [release_token]}
secrets:
  release_token: {environment: release_token}
```

`container-publish.yml` takes the same secret and gives it to BuildKit, for the
builds with an empty `source_image` or `rebuild: true`. A pull request from a
fork has no secrets, and Compose then mounts an empty file. A `RUN` that needs
the value tests it, for example with `test -s /run/secrets/<id>`, and fails.

Do not pass the caller's own `GITHUB_TOKEN` as `container_token`. A job token
keeps the permissions of the job that uses it, and this job holds `contents: read`
only. `docker login` succeeds, and the pull then fails with `denied`, also when
the calling job holds `packages: read`. Pass a personal access token (classic,
`read:packages`) or an app token that can read the package. The job can get
`packages: read` only in a major release, because a caller that does not grant it
stops with `startup_failure` (CI-031, CDO-SMOKEREAD-001).

A failed run prints `docker compose ps`, the health-check output of each
unhealthy container, and the last 100 log lines of each container. The job log
is readable by everybody who can see the run, so a smoke stack must not log
secrets.

Runs `docker compose up --wait` and always removes the project. The state of each
service decides the result. A one-shot service must end with 0: that is a service
with `restart: "no"`, or one that another service waits for with
`service_completed_successfully`. Every other service must run, and be healthy when
it has a health check. Callers that
boot a heavy stack opt in by calling the workflow. `container-iac` still
validates config and KICS and does not start containers. Pass the same
`env_files` the stack needs to render.

`stacks` brings several projects up one after another. Each line is a compose
file, or `compose_file|env_file`. The job removes a project before it starts
the next line. Leave `compose_files` empty when `stacks` is set.

`http_checks` finds header and proxy faults that a health check does not see. It
runs while the stack is up, so it needs `compose_files` or exactly one stack:

```yaml
http_checks: |
  http://127.0.0.1:8080/ | 200 | Content-Type: text/html | X-Frame-Options: DENY
  http://127.0.0.1:8080/assets/app.js | 200 | X-Content-Type-Options: nosniff
  http://127.0.0.1:8080/old | 301 | Location: /new
```

The status is exact and a redirect is not followed. Each header must be present
and contain the text. List every path that has its own proxy block, because such
a block can drop the headers of its parent. To keep the stack away from external
services, pass an env file in `env_files` that turns them off.

## container-iac.yml

| Input | Default |
|-------|---------|
| `paths` | `.` |
| `exclude_paths` | `""` |
| `compose_files` | `""` |
| `stacks` | `""` (one stack per line: `compose_file` or `compose_file\|env_file`) |
| `env_files` | `""` (passed as `docker compose --env-file` to config and the gates) |
| `kics_config` | `.github/kics.config` |
| `concurrency_suffix` | `""` (distinguishes parallel calls in one run, also in the artifact name and the SARIF category) |
| `upload_sarif` | `true`. Set `false` without code scanning |

`stacks` or `compose_files` that hold only blanks or comments fail, and so does a
`kics_config` that does not exist (CI-035).

KICS `exclude-queries` IDs and why each is suppressed (not fixed) are recorded in
[`docs/kics-exclusions.md`](kics-exclusions.md) (DOCKER-LINT-002).

Guardrails 1.12.0 names two KICS queries that may be ignored **per service**, not
per file, when the matching compose rule already holds:

| Query | When a per-service ignore is enough |
|-------|--------------------------------------|
| `698ed579` | One-shot service (`restart: "no"`, dependents use `service_completed_successfully`) — DOCKER-COMPOSE-002 |
| `ce76b7d0` | `cap_drop: [ALL]` is already set — DOCKER-COMPOSE-005 |

Do not put those IDs in a file-wide `exclude-queries` list.

When `compose_files` is set, `scripts/check-compose-gates.sh` also enforces
measurable DOCKER-COMPOSE rules on every service, also one behind `profiles:`:

| Rule | Fails when |
|------|------------|
| 001 | The image has no digest |
| 002 | The service has no `restart:`, or its health check is missing or disabled |
| 005 | More services are privileged than the cap allows |
| 006 | A published port, also one with a random host port, is not bound to the default interface |
| 007 | The service has no memory limit or no positive `pids_limit` |

A service with `restart: "no"` is one-shot. It needs no health check and no
`pids_limit`. The `deploy:` form of the restart policy and of the limits
counts too. Unmeasurable rules (bind-mount comments, volume
backup docs) stay documented here.

`KICS_IMAGE` is a digest-pinned workflow env (`checkmarx/kics@sha256:…`), not a
Dockerfile `FROM` and not a GitHub Action. Dependabot cannot manage it (docker
ecosystem watches `/docker/ci-container` only). Refresh the pin in
`container-iac.yml` when Checkmarx publishes a new image tag; see the comment in
`.github/dependabot.yml` (CDO-WF-004-T3).

## container-devcontainer.yml

| Input | Default |
|-------|---------|
| `dockerfile` | `.devcontainer/Dockerfile` (used when `dockerfiles` is empty) |
| `dockerfiles` | `""` (newline-separated; devcontainer and Molecule fixtures) |
| `allow_missing` | `false` (a missing Dockerfile fails unless this is true) |
| `working_directory` | `.` |
| `structure_test_config` | `""` (skip when empty) |
| `scripts_ref` | `""` |
| `runner_image` | `""` (host install when empty) |
| `concurrency_suffix` | `""` (distinguishes parallel calls in one run) |
| `blocking` | `false` |

Lints the devcontainer Dockerfile (hadolint) and optionally runs
container-structure-test when `structure_test_config` is set.

## container-handoff-cleanup.yml

Deletes a GHCR package **version** only when its tags are solely the ephemeral
`ci-run-*` tag and no tagged index needs its manifest. A publish wraps the handoff
manifest in an index, so a published manifest can have no other tag. The job reads
every tagged index first. It keeps the version when one needs it, and fails when
one cannot be read. Call it when the run did not publish.
A 404 (package never created) is success. Any other API error fails the job.

## container-registry-sweep.yml

Lists, and with `delete: true` deletes, the old `ci-run-*` handoff versions of a
GHCR package that nothing references. It catches what `container-handoff-cleanup`
leaves behind when a run is cancelled. Call it from a schedule.

- A candidate has at least one tag, every tag starts with `ci-run-`, and it was
  last updated more than `days` days ago. An untagged version never is: it can be
  a platform manifest of a published index.
- Every other tagged version is read as an index, except a signature version
  (`sha256-*` tags). A candidate that one of them references stays, with a warning.
- A list or read error stops the job before the first deletion, and a package
  with no version is an error (CI-035).
- Two jobs, one per mode: `list` holds `packages: read`, and `delete` holds
  `packages: write`, runs only with `delete: true`, and lists again before it
  deletes (CDO-SWEEPRO-001, CI-025).

| Input | Default | Notes |
|-------|---------|-------|
| `package` | required | GHCR package name |
| `owner` | `github.repository_owner` | A user account |
| `days` | `14` | Age after which a handoff version is old |
| `delete` | `false` | Delete the candidates. The default only lists them |
| `scripts_ref` | `""` | A cross-repo caller passes the commit or tag of the `uses:` pin. A branch is rejected (CI-034) |

`scripts/registry-sweep-local.sh` runs the sweep against a local registry: a
published index over one handoff keeps it, and only the orphan is deleted.

## Scan upload and deviation report

These are callers in this repository, not reusables of it. They call
commondevops at the pin.

| Caller job | Runs when | Sends |
|------------|-----------|-------|
| `upload-scans` of `containerdevops-ci.yml` | A push or a manual run on `main` and the variable `DEFECTDOJO_URL` is set | `common-*-results*` and `kics-results*` |
| `upload-scans` of `containerdevops-security.yml` | A scheduled or manual run on `main` and `DEFECTDOJO_URL` is set | `common-*-results*`, `kics-results*`, and the `published-*` rescans |
| `upload-scans` of `ci-container-image.yml` | A scheduled or manual run on `main` and `DEFECTDOJO_URL` is set | `container-scan-*` |
| `report` of `guardrails-report.yml` | A release tag; it sends nothing while `FORSETI_URL` is unset | `docs/guardrail-deviations.yml` |

The optional secrets `CF_ACCESS_CLIENT_ID` and `CF_ACCESS_CLIENT_SECRET` pass a
Cloudflare Access service token. The upload reads the report by its file name
(`trivy.sarif`, `grype.json`, `gitleaks.json`, `semgrep.json`, `zizmor.sarif`,
`dockle.json`, `*.cdx.json`, and `results.json` in a folder that names KICS).

## artifact-sweep.yml

Scheduled / `workflow_dispatch` job that deletes leftover `container-image*`
Actions artifacts and `docker/build-push-action` build records (`*.dockerbuild`).
Does not delete GHCR packages or scan-result artifacts.
