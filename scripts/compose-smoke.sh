#!/usr/bin/env bash
# Boot a Compose project and tear it down (CDO-SMOKE-001, DOCKER-LINT-003).
#
# Env:
#   COMPOSE_FILES      space-separated compose files
#   COMPOSE_ENV_FILES  space-separated env files passed to --env-file
#   COMPOSE_STACKS     optional. Each non-empty line is compose_file or
#                      compose_file|env_file. Stacks come up one after another.
#   COMPOSE_PROJECT    project name (default: compose-smoke)
#   COMPOSE_LOG_LINES  log lines per container after a failure (default: 100)
#   COMPOSE_SETTLE_SECONDS  time for one-shot services to end (default: 60)
#   BUILD_SECRETS      optional. Lines of id=value. Each one becomes the variable
#                      id, which a compose file reads as a build secret.
#   HTTP_CHECKS        optional. Lines for http_checks.py. They run while the stack
#                      is up, so they need COMPOSE_FILES or exactly one stack.
# Requires: docker, python3. COMPOSE_FILES or COMPOSE_STACKS is required.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"

if ! command -v docker >/dev/null 2>&1; then
	echo "error: docker is required" >&2
	exit 1
fi

if [[ -z "${COMPOSE_FILES:-}" && -z "${COMPOSE_STACKS:-}" ]]; then
	echo "error: COMPOSE_FILES or COMPOSE_STACKS is required" >&2
	exit 2
fi

# The messages name no line, because a line holds a secret (DOCKER-SEC-005).
if [[ -n "${BUILD_SECRETS:-}" ]]; then
	while IFS= read -r line || [[ -n "${line}" ]]; do
		line="${line%$'\r'}"
		[[ -z "${line}" ]] && continue
		if [[ ! "${line}" =~ ^[A-Za-z_][A-Za-z0-9_]*= ]]; then
			echo "error: each build_secrets line is id=value, and the id is a variable name (letters, digits, _)" >&2
			exit 2
		fi
		# Actions masks the whole secret line, and the value can be logged alone.
		if [[ "${GITHUB_ACTIONS:-}" == "true" && -n "${line#*=}" ]]; then
			echo "::add-mask::${line#*=}"
		fi
		export "${line%%=*}=${line#*=}"
	done <<<"${BUILD_SECRETS}"
	unset BUILD_SECRETS
fi

# The EXIT trap removes the stack, so print the cause of a failure first.
# Container logs go to the job log: a stack must not log secrets.
show_failure() {
	local id
	echo "::group::Compose state and logs"
	docker compose "$@" ps --all || true
	while IFS= read -r id; do
		[[ -n "${id}" ]] || continue
		docker inspect --format \
			'{{with .State.Health}}{{if ne .Status "healthy"}}{{$.Name}} is {{.Status}}{{range .Log}}{{println}}exit {{.ExitCode}}: {{.Output}}{{end}}{{end}}{{end}}' \
			"${id}" | tail -n 20 || true
	done < <(docker compose "$@" ps --all --quiet || true)
	docker compose "$@" logs --no-color --tail "${COMPOSE_LOG_LINES:-100}" || true
	echo "::endgroup::"
}

check_http() {
	if [[ -n "${HTTP_CHECKS:-}" ]]; then
		python3 "${HERE}/http_checks.py"
	fi
}

smoke_one() {
	local project="$1"
	shift
	local -a env_args=()
	local -a file_args=()
	local compose_file env_file
	while [[ $# -gt 0 ]]; do
		case "$1" in
		--env-file)
			env_file="$2"
			if [[ ! -f "${env_file}" ]]; then
				echo "error: env file not found: ${env_file}" >&2
				exit 2
			fi
			env_args+=(--env-file "${env_file}")
			shift 2
			;;
		*)
			compose_file="$1"
			if [[ ! -f "${compose_file}" ]]; then
				echo "error: compose file not found: ${compose_file}" >&2
				exit 2
			fi
			file_args+=(-f "${compose_file}")
			shift
			;;
		esac
	done

	# Expand now. A later EXIT trap must not read locals that have gone.
	local down_cmd
	printf -v down_cmd 'docker compose --project-name %q' "${project}"
	local arg
	for arg in "${env_args[@]}" "${file_args[@]}"; do
		printf -v down_cmd '%s %q' "${down_cmd}" "${arg}"
	done
	down_cmd+=" down --remove-orphans --timeout 20 || true"
	# shellcheck disable=SC2064
	trap "${down_cmd}" EXIT

	echo "Smoke up --wait project=${project}"
	local -a options=(--project-name "${project}" "${env_args[@]}" "${file_args[@]}")
	docker compose "${options[@]}" up --wait ||
		echo "up --wait returned an error. It does so for a one-shot service that has ended, so the states decide."
	if ! python3 "${HERE}/compose_settle.py" "${COMPOSE_SETTLE_SECONDS:-60}" "${options[@]}" ||
		! check_http; then
		show_failure "${options[@]}"
		echo "error: smoke failed project=${project}" >&2
		exit 1
	fi
	eval "${down_cmd}"
	trap - EXIT
	echo "Smoke up succeeded project=${project}"
}

# Builders and Compose versions differ, so name them in every run.
docker version --format 'Docker client {{.Client.Version}}, server {{.Server.Version}}'
docker compose version

base="${COMPOSE_PROJECT:-compose-smoke}"

if [[ -n "${COMPOSE_STACKS:-}" ]]; then
	if [[ -n "${HTTP_CHECKS:-}" && "$(grep -cvE '^[[:space:]]*(#|$)' <<<"${COMPOSE_STACKS}")" -gt 1 ]]; then
		echo "error: HTTP_CHECKS needs exactly one stack. Call the workflow once for each stack." >&2
		exit 2
	fi
	index=0
	while IFS= read -r line || [[ -n "${line}" ]]; do
		line="${line#"${line%%[![:space:]]*}"}"
		line="${line%"${line##*[![:space:]]}"}"
		[[ -z "${line}" || "${line}" == \#* ]] && continue
		index=$((index + 1))
		compose_file="${line%%|*}"
		if [[ "${line}" == *"|"* ]]; then
			env_file="${line#*|}"
			smoke_one "${base}-${index}" --env-file "${env_file}" "${compose_file}"
		else
			smoke_one "${base}-${index}" "${compose_file}"
		fi
	done <<<"${COMPOSE_STACKS}"
	if [[ "${index}" -eq 0 ]]; then
		echo "error: COMPOSE_STACKS has no stacks" >&2
		exit 2
	fi
	exit 0
fi

args=()
# shellcheck disable=SC2086
for env_file in ${COMPOSE_ENV_FILES:-}; do
	args+=(--env-file "${env_file}")
done
# shellcheck disable=SC2086
for compose_file in ${COMPOSE_FILES}; do
	args+=("${compose_file}")
done
smoke_one "${base}" "${args[@]}"
