# ci-container (GitHub Packages)

Short-lived CI toolchain image for container jobs. Extends `ci-lint` with dive
and container-structure-test. Not a product runtime — no `HEALTHCHECK`.

## Image

| Item | Value |
|------|--------|
| GHCR | `ghcr.io/pirlruc/ci-container` |
| Architectures | `linux/amd64` |
| User | non-root `1000:1000` |
| Base | `ghcr.io/pirlruc/ci-lint` (digest-pinned at publish) |

### Tags

| Tag | Meaning |
|-----|---------|
| `6.28.0` / `6.28.0-alpine` | Alpine `sha256:78c940dd1ec9147fbce7afe5c1f3437ea68386f4c68f6cfd536c1a5b5af5767b` |
| `6.28.0-debian` | Debian `sha256:98bc39527c1ff19b053b5583543d942c513291a9fe2ac25c4e83c8712f99efcc` |
| `6.27.0` / `6.27.0-alpine` (previous) | Alpine `sha256:b81a0f3ba4e6da05a8f768eb943432390a4cf81cc14e3cdd40b5708c26946ab4` |
| `6.27.0-debian` (previous) | Debian `sha256:2668c15376ea24096574a849caa8830e9359c2490aecdd7bfbca5618095a0312` |
| `6.26.0` / `6.26.0-alpine` (previous) | Alpine `sha256:65ba92465562fe57711c56a0b6937003c946f6bb4fd91d75f65a1247c0369b7e` |
| `6.26.0-debian` (previous) | Debian `sha256:b82747fda9c8290040d5ee5aa74e82349e740dbfb3f8e354a64cce734a0ea442` |
| `6.19.0` / `6.19.0-alpine` (previous) | Alpine `sha256:cb4540445cf27257401b2796f0fa7be22522002dc62beedbd7e8b6785a70b45a` |
| `6.19.0-debian` (previous) | Debian `sha256:2c72df925af3af8c2728c15d674ef139165cf69d8a36adef8da3e9172a88b4ea` |
| `6.15.0` / `6.15.0-alpine` (previous) | Alpine `sha256:264d8b8711ed1d1c3e3fb39873c7fc4df92e73b44176cc1030dc3b31ec2a871c` |
| `6.15.0-debian` (previous) | Debian `sha256:2af6a1f0a365778568a203c98b8d5a31d417ea7673b96fced8c29294823a0871` |
| `6.8.1` / `6.8.1-alpine` (previous) | Alpine `sha256:80f11be27aa17dafef168678a23d98e30320d358759bcf0ddb77fa52d3cd335a` |
| `6.8.1-debian` (previous) | Debian `sha256:9df2e1b544d10d893f304ada7174de030573097b0c3b29e68037ce1fbeea946c` |
| `6.8.0` / `6.8.0-alpine` (previous) | Alpine `sha256:80940e1e17a71884052ce3b4859c3c1741e554b5087df1864a89c10a00312264` |
| `6.8.0-debian` (previous) | Debian `sha256:b1910e253e5941d25158a21a4283006f056ec7b8a4a7b539581d10d110458dd0` |
| `6.4.0` / `6.4.0-alpine` | Alpine `sha256:c4b151f4f60325d2e4fe828cd741b3c1983c1c758365a971e8b053e9256d4f55` |
| `6.4.0-debian` | Debian `sha256:060c38bf00328acec25a474d668adf80ec984c3531c71c6a13b53d70e0605776` |
| `6.3.0` / `6.3.0-alpine` | Previous Alpine `sha256:b70472adbfb4a25d61bf92e7a3d957af17525872be5a17d8cc171c003e70e106` |
| `6.3.0-debian` | Previous Debian `sha256:1a559f798141722373600d2191b87bb4e5d037ab0a159b67b16b40dca96680c6` |
| `6.2.0` / `6.2.0-alpine` | Previous Alpine `sha256:8f8b9c76e0f06ef398773646a2ea2e53f479a9b94951396f79f042b8bfb1d7cd` |
| `6.2.0-debian` | Previous Debian `sha256:ef458ee21bc5c5d679471bce14ff98c8cb9918357f8fdd022399a43c8f0d27cc` |
| `6.0.7` / `6.0.7-alpine` | Previous Alpine `sha256:9cecca568d67dfe3debad6431153accf7fb466e08f2b97f08950b3018affe1d9` |
| `6.0.7-debian` | Previous Debian `sha256:dc0c7444fa56183064e8de599fa9ac94affca67c77aa403720192d232548ac0f` |
| `6.0.5` / `6.0.5-alpine` | Previous Alpine `sha256:09b97b6c4dfdde9f43113c1000bbae2f80aaae194725ffe1e8f1ccc8ff3204e0` |
| `6.0.5-debian` | Previous Debian `sha256:38fb1ced38c9e128036a4dfdbf719ca633d6a926384f7f1d78b8d13eb628afed` |
| `6.0.2` / `6.0.2-alpine` | Previous Alpine `sha256:8acbde10296d715f02174d0825689276fbcb46186c888ecb4ede82b2110a8f1a` |
| `6.0.2-debian` | Previous Debian `sha256:6e0df10282985ac503cee69f869f1784789735713c9c5e5f2d52070280792cd4` |
| `6.0.0` / `6.0.0-alpine` | Previous Alpine `sha256:10f60eae5efd277c78f8f9c7e27e5376e8f4b1ed299eae7756a5c332c0b48f05` |
| `6.0.0-debian` | Previous Debian `sha256:80ee93aa0a702374c6072d637f4ae46b0f1302ca5da610b62dc5f1511133025e` |
| `5.0.3` / `5.0.3-alpine` | Previous Alpine `sha256:3aeed6541a875ff4b4c0954cb838a1414800c0f3231970acbb7e2bbef9783d00` |
| `5.0.3-debian` | Immutable Debian `sha256:14f26db2831086123bf79caa3aac39e337edcc565d41ea894a376f463d850ef7` |
| `5.0.0` / `5.0.0-alpine` | Previous Alpine `sha256:0d4328a0b6051a87df5baa70b19edeaa521ee479462268fe7b2be619209a42d4` |
| `5.0.0-debian` | Previous Debian `sha256:a4d6a2dd0c9ea1d6e09c78962e7fc918e42607e3461489bf17c1118308582c86` |
| `latest` / `latest-alpine` | Latest non-prerelease Alpine publish |
| `latest-debian` | Latest non-prerelease Debian publish |
| `sha-<git>` / `sha-<git>-alpine` / `sha-<git>-debian` | Exact git SHA of the published commit |

Alpine owns the unsuffixed `ci-container` tags. `ci-lint` unsuffixed is Debian
from 5.3.0, for a different reason. Prefer an explicit
`-alpine` / `-debian` suffix when the libc matters; prefer a digest in production.
`latest` equals `latest-alpine` (`flavor: latest=false`). A monthly rebuild may
move `latest` off the SemVer tag — pin the digest, not `latest`.

## Authentication

If the package is public, anonymous pulls work:

```bash
docker pull ghcr.io/pirlruc/ci-container:6.28.0
```

If the package is private, authenticate with a PAT that has `read:packages`:

```bash
echo "$CR_PAT" | docker login ghcr.io -u USERNAME --password-stdin
docker pull ghcr.io/pirlruc/ci-container:6.28.0
# or
docker pull ghcr.io/pirlruc/ci-container@sha256:78c940dd1ec9147fbce7afe5c1f3437ea68386f4c68f6cfd536c1a5b5af5767b
```

## Use as a GitHub Actions job container

```yaml
jobs:
  lint:
    runs-on: ubuntu-24.04
    container:
      image: ghcr.io/pirlruc/ci-container@sha256:78c940dd1ec9147fbce7afe5c1f3437ea68386f4c68f6cfd536c1a5b5af5767b
      credentials:
        username: ${{ github.actor }}
        password: ${{ secrets.GITHUB_TOKEN }}
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - run: hadolint Dockerfile
```

Grant the package **Actions** Read access for the calling repository when using
`GITHUB_TOKEN`, or pass a PAT with `read:packages`.

## Quick start (local)

```bash
docker run --rm -v "$PWD:/workspace:ro" -w /workspace \
  ghcr.io/pirlruc/ci-container:6.28.0 \
  hadolint Dockerfile
```

Hardened local run:

```bash
docker run --rm \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,noexec,nosuid,size=256m \
  -v "$PWD:/workspace:ro" -w /workspace \
  ghcr.io/pirlruc/ci-container:6.28.0 \
  hadolint Dockerfile
```

## What is inside

Everything in `ci-lint`, plus:

| Tool | Role |
|------|------|
| dive | Image layer efficiency |
| container-structure-test | Image structure / command tests |

Not included: syft, grype, trivy, grant, cosign (use `ci-supply-chain` or the
plain runner).

## Verify a publish

```bash
docker pull ghcr.io/pirlruc/ci-container@sha256:78c940dd1ec9147fbce7afe5c1f3437ea68386f4c68f6cfd536c1a5b5af5767b

cosign verify \
  --certificate-identity-regexp '^https://github.com/pirlruc/containerdevops/\.github/workflows/container-publish\.yml@' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  ghcr.io/pirlruc/ci-container@sha256:78c940dd1ec9147fbce7afe5c1f3437ea68386f4c68f6cfd536c1a5b5af5767b
```

Signing runs only when the source repository is public (`sign: true`).

## Vulnerabilities

Donor Go binaries (dive, structure-test, actionlint) embed dependency CVEs that
only clear when upstream publishes a newer digest. The publish gate uses
`--pkg-types library`.

## License

Apache License 2.0 for the files of this repository: see
<https://github.com/pirlruc/containerdevops/blob/main/LICENSE> and
<https://github.com/pirlruc/containerdevops/blob/main/NOTICE>. Each tool in the
image keeps its own licence.
