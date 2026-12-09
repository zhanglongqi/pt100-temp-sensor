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
service_file="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/pt100-temp-sensor.service"
if [ -e "$service_file" ] || [ -L "$service_file" ]; then
	printf 'Keeping existing user service: %s\n' "$service_file"
else
	install -Dm644 pt100-temp-sensor.service "$service_file"
fi

if [ "${1:-}" = '--hwmon' ]; then
	hwmon_config="$service_file.d/hwmon.conf"
	if [ ! -e "$hwmon_config" ] && [ ! -L "$hwmon_config" ]; then
		mkdir -p -- "$service_file.d"
		(set -C; printf '[Service]\nEnvironment=PT100_TEMP_SENSOR_HWMON=1\n' > "$hwmon_config")
	fi
fi
systemctl --user enable pt100-temp-sensor.service
systemctl --user restart pt100-temp-sensor.service
printf 'Installed: %s\n' "$HOME/.local/bin/pt100-temp-sensor"
