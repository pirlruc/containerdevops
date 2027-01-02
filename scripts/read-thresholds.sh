#!/usr/bin/env bash
# Read a threshold key from a YAML profile (vendored or guardrails submodule).
# CI-022 / CI-035: missing file, missing key, or empty value fails closed.
set -euo pipefail
KEY="${1:?threshold key required}"
FILE="${2:-scripts/docker.profile.thresholds.yml}"
if [[ ! -f "${FILE}" ]]; then
	echo "Missing ${FILE}; vendor or pass an explicit thresholds path." >&2
	exit 1
fi
LINE="$(grep -E "^${KEY}:" "${FILE}" | head -1 || true)"
if [[ -z "${LINE}" ]]; then
	echo "missing threshold key '${KEY}' in ${FILE}" >&2
	exit 1
fi
# A quoted value keeps its spaces and its # characters. An unquoted value ends
# before a comment, and a comment alone is no value.
VALUE="${LINE#*:}"
VALUE="${VALUE%$'\r'}"
VALUE="${VALUE#"${VALUE%%[![:space:]]*}"}"
double='^"([^"]*)"[[:space:]]*(#.*)?$'
single="^'([^']*)'[[:space:]]*(#.*)?\$"
comment='(^|[[:space:]])#.*$'
if [[ "${VALUE}" =~ ${double} || "${VALUE}" =~ ${single} ]]; then
	VALUE="${BASH_REMATCH[1]}"
elif [[ "${VALUE}" == [\"\']* ]]; then
	echo "unreadable quoted value of '${KEY}' in ${FILE}" >&2
	exit 1
else
	if [[ "${VALUE}" =~ ${comment} ]]; then
		VALUE="${VALUE%"${BASH_REMATCH[0]}"}"
	fi
	VALUE="${VALUE%"${VALUE##*[![:space:]]}"}"
fi
if [[ -z "${VALUE}" ]]; then
	echo "empty threshold key '${KEY}' in ${FILE}" >&2
	exit 1
fi
printf '%s\n' "${VALUE}"
