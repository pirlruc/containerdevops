# syntax=docker/dockerfile:1
# Container CI tooling image — extends commondevops ci-lint with dive + structure-test.
# Build with: docker build -f docker/ci-container/Dockerfile docker/ci-container
# Publish target: ghcr.io/pirlruc/ci-container (and Docker Hub pirlruc/ci-container).
# KICS stays a separate digest-pinned image (container-iac.yml).
#
# The final FROM is the ci-lint 6.22.0 linux/amd64 digest (CI-026).
#
# No HEALTHCHECK: short-lived CI toolchain (CLI job container), not a supervised
# service (DOCKER-RUN-002 / DOCKER-RUN-006).
# kics-scan disable=b03a748a-542d-44f4-bb86-9199ab4fd2d5


# dive is built from upstream commit a998451 (2026-11-30). v0.13.1 is
# still the newest release. That commit no longer links
# github.com/docker/docker, so the binary needs no scanner ignore
# (CDO-DOCKERMOD-001). Go back to a release tag when there is one. Its efficiency
# score can differ from v0.13.1, which the hosted build job still installs.
# container-structure-test v1.22.1 is rebuilt on Go 1.27.
# docker/cli 29.2.1 is required by the current Trivy database. Static binaries,
# so the Alpine variant copies the same artifacts.
# The final stage is a literal digest (Scorecard Pinned-Dependencies). ci-lint 6.22.0
# linux/amd64. Debian owns the unsuffixed tag.

FROM dhi.io/golang:1.27-debian13-dev@sha256:96d806c2db501bfef331362e2e63e046978fe86702beae0024cf0b243eb03bbd AS dive-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/wagoodman/dive.git \
 && git fetch --depth 1 origin a998451ea66676a37ec7fe690e0256db0f839004 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "a998451ea66676a37ec7fe690e0256db0f839004" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go get -modfile=/tmp/go.mod golang.org/x/crypto@v0.61.0 golang.org/x/net@v0.65.0 golang.org/x/text@v0.45.0 github.com/klauspost/compress@v1.20.5 github.com/containerd/containerd/v2@v2.4.2 go.opentelemetry.io/otel@v1.47.0 go.opentelemetry.io/otel/trace@v1.47.0 github.com/go-jose/go-jose/v4@v4.1.6 \
 && CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -tags containers_image_openpgp,exclude_graphdriver_btrfs -ldflags="-s -w -X main.version=0.13.1-a998451" -o /out/dive ./cmd/dive \
 && go version -m /out/dive >/tmp/dive.txt && ! grep -E 'github.com/docker/docker[[:space:]]' /tmp/dive.txt \
 && test -z "$(git status --porcelain)"

FROM dhi.io/golang:1.27-debian13-dev@sha256:96d806c2db501bfef331362e2e63e046978fe86702beae0024cf0b243eb03bbd AS cst-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/GoogleContainerTools/container-structure-test.git \
 && git fetch --depth 1 origin tag v1.22.1 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "1e1bb81e5272bf616f3ee87d5e085e2f90d94917" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go get -modfile=/tmp/go.mod golang.org/x/crypto@v0.61.0 golang.org/x/net@v0.65.0 golang.org/x/text@v0.45.0 github.com/klauspost/compress@v1.20.5 github.com/containerd/containerd@v1.7.33 github.com/docker/cli@v29.2.1+incompatible github.com/containerd/errdefs@v1.0.0 github.com/moby/moby/client@v0.2.2 github.com/moby/sys/atomicwriter@v0.1.0 \
 && CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w -X github.com/GoogleContainerTools/container-structure-test/pkg/version.version=v1.22.1" -o /out/container-structure-test ./cmd/container-structure-test \
 && test -z "$(git status --porcelain)"

# ci-lint 6.22.0 linux/amd64. Pin the platform manifest, not the tag index.
FROM ghcr.io/pirlruc/ci-lint@sha256:2794301842c92ac6c63b75bdae7ca4f833f4cc4d20ca28b23664bf0414af38b3

LABEL org.opencontainers.image.title="ci-container" \
      org.opencontainers.image.description="Short-lived CI toolchain image for container jobs: ci-lint plus dive and container-structure-test. Debian 13 variant. Non-root 1000:1000, linux/amd64." \
      org.opencontainers.image.source="https://github.com/pirlruc/containerdevops" \
      org.opencontainers.image.url="https://hub.docker.com/r/pirlruc/ci-container" \
      org.opencontainers.image.documentation="https://hub.docker.com/r/pirlruc/ci-container" \
      org.opencontainers.image.vendor="pirlruc" \
      org.opencontainers.image.licenses="Apache-2.0"

USER root

COPY --from=dive-build /out/dive /usr/local/bin/dive
COPY --from=cst-build /out/container-structure-test /usr/local/bin/container-structure-test

WORKDIR /workspace
# The base may already have the user. Look the ids up in the files: BusyBox `id`
# reads 1000 as a name, so `id -u 1000` wrote the user twice (CDO-DUPUSER-001).
RUN if ! grep -q '^[^:]*:[^:]*:1000:' /etc/passwd; then \
      printf 'ci:x:1000:1000::/home/ci:/bin/sh\n' >> /etc/passwd; \
      mkdir -p /home/ci; \
    fi; \
    if ! grep -q '^[^:]*:[^:]*:1000:' /etc/group; then \
      printf 'ci:x:1000:\n' >> /etc/group; \
    fi; \
    chown -R 1000:1000 /workspace; \
    if [ -d /home/ci ]; then chown -R 1000:1000 /home/ci; fi
RUN find / -xdev -type f \( -perm -4000 -o -perm -2000 \) -exec chmod a-s {} +
USER 1000:1000

ENTRYPOINT []
CMD ["sh"]
