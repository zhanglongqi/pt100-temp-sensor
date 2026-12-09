ifneq ($(KERNELRELEASE),)
obj-m := pt100_hwmon.o
else
KDIR ?= /lib/modules/$(shell uname -r)/build

.PHONY: all install install-built clean
all:
	$(MAKE) -C "$(KDIR)" M="$(CURDIR)" modules

install: all
	$(MAKE) install-built

install-built: pt100_hwmon.ko
	@if grep -q '^NoNewPrivs:[[:space:]]*1$$' /proc/self/status; then \
		echo 'Install needs administrator authorization. Open Konsole from the desktop launcher and rerun the install command there.' >&2; \
		exit 1; \
	fi
	pkexec /bin/sh -ec '\
		kernel_release=$$(uname -r); \
		case "$$(modinfo -F vermagic "$$1/pt100_hwmon.ko")" in \
			"$$kernel_release "*) ;; \
			*) echo "PT100 module does not match $$kernel_release. Run ./build.sh --hwmon again." >&2; exit 1 ;; \
		esac; \
		install -Dm644 "$$1/pt100_hwmon.ko" "/lib/modules/$$kernel_release/extra/pt100_hwmon.ko"; \
		depmod -a "$$kernel_release"; \
		install -Dm644 "$$1/70-pt100.rules" /etc/udev/rules.d/70-pt100.rules; \
		udevadm control --reload; \
		modprobe pt100_hwmon; \
		install -Dm644 "$$1/70-pt100.conf" /etc/modules-load.d/70-pt100.conf; \
		udevadm trigger --settle --subsystem-match=misc --sysname-match=pt100' sh "$(CURDIR)"

clean:
	$(MAKE) -C "$(KDIR)" M="$(CURDIR)" clean
endif
