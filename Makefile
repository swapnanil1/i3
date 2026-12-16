.PHONY: check lint packages
check: lint
	@tests/check
	@tests/install
	@tests/integrations

lint:
	@for file in install.sh scripts/* tests/*; do bash -n "$$file" || exit 1; done
	@shellcheck -S warning install.sh scripts/* tests/*

packages:
	@pacman -Si $$(cat packages/*.txt) xf86-video-amdgpu vulkan-radeon linux-firmware-amdgpu amd-ucode intel-ucode network-manager-applet nm-connection-editor bluez bluez-utils blueman >/dev/null
	@echo 'Arch packages available in local sync database'

.PHONY: smoke
smoke:
	@tests/x11
