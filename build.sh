#!/bin/sh
set -eu

if [ "$#" -ne 0 ] && { [ "$#" -ne 1 ] || [ "$1" != '--hwmon' ]; }; then
	printf 'Usage: %s [--hwmon]\n' "$0" >&2
	exit 2
fi

cd -- "$(dirname -- "$0")"
if [ -n "${VIRTUAL_ENV:-}" ] && [ "$VIRTUAL_ENV" != "$PWD/.venv" ]; then
	PATH=$(printf '%s\n' "$PATH" | tr ':' '\n' | grep -Fxv -- "${VIRTUAL_ENV%/}/bin" | paste -sd ':')
	export PATH
	unset VIRTUAL_ENV
fi

build_dir=$(mktemp -d)
trap 'command rm -rf -- "$build_dir"' EXIT

poetry install --with build --no-interaction
poetry run python -m PyInstaller --onefile --name pt100-temp-sensor \
	--workpath "$build_dir/build" --specpath "$build_dir" --distpath "$PWD/dist" temp_sensor.py

printf 'Built: %s\n' "$PWD/dist/pt100-temp-sensor"
if [ "${1:-}" = '--hwmon' ]; then
	make -C hwmon
	printf 'Built: %s\n' "$PWD/hwmon/pt100_hwmon.ko"
fi
