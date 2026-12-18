.PHONY: check lint packages
check: lint
	@python3 -B productivity/test_desk.py
	@tests/check
	@tests/install
	@tests/integrations

SCRIPTS := install.sh $(wildcard scripts/* xorg/*.sh) $(filter-out %.c,$(wildcard tests/*))
lint:
	@for file in $(SCRIPTS); do bash -n "$$file" || exit 1; done
	@shellcheck -S warning $(SCRIPTS)

packages:
	@pacman -Si $$(cat packages/*.txt) xf86-video-amdgpu vulkan-radeon linux-firmware-amdgpu amd-ucode intel-ucode network-manager-applet nm-connection-editor bluez bluez-utils blueman >/dev/null
	@echo 'Arch packages available in local sync database'

.PHONY: smoke
smoke:
	@tests/x11

.PHONY: compatibility
compatibility:
	@I3_TEST_SDL=1 tests/x11
