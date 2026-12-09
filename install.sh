#!/bin/sh
set -eu

if [ "$#" -ne 0 ] && { [ "$#" -ne 1 ] || [ "$1" != '--hwmon' ]; }; then
	printf 'Usage: %s [--hwmon]\n' "$0" >&2
	exit 2
fi

cd -- "$(dirname -- "$0")"
if [ ! -x dist/pt100-temp-sensor ]; then
	printf 'Executable is missing. Run ./build.sh first.\n' >&2
	exit 1
fi

if [ "${1:-}" = '--hwmon' ]; then
	if [ ! -f hwmon/pt100_hwmon.ko ]; then
		printf 'Kernel module is missing. Run ./build.sh --hwmon first.\n' >&2
		exit 1
	fi
	make -C hwmon install-built
fi

install -Dm755 dist/pt100-temp-sensor "$HOME/.local/bin/pt100-temp-sensor"
if [ "${1:-}" = '--hwmon' ]; then
	install -Dm644 pt100-temp-sensor.service "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/pt100-temp-sensor.service"
	systemctl --user enable pt100-temp-sensor.service
	systemctl --user restart pt100-temp-sensor.service
fi
printf 'Installed: %s\n' "$HOME/.local/bin/pt100-temp-sensor"
