#!/bin/sh
# DOCKER-LINT-005. FATAL fails. WARN is printed and does not fail.
set -eu

image="${1:?image ref}"
dockle_image="docker.io/goodwithtech/dockle:v0.4.15@sha256:eade932f793742de0aa8755406c7677cd7696f8675b6180926f7eeffa7abe6b9"

docker run --rm \
	-v /var/run/docker.sock:/var/run/docker.sock \
	"${dockle_image}" \
	--exit-code 1 \
	--exit-level fatal \
	"${image}"
