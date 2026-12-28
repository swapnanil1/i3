# make check   run everything verifiable without a login session
SCRIPTS := install.sh session/i3-desktop $(wildcard scripts/*)

.PHONY: check syntax lint unit session packages dry-run

check: syntax lint unit session dry-run
	@echo "all available checks completed"

syntax:
	@for f in $(SCRIPTS); do bash -n "$$f" || exit 1; done; echo "syntax  ok ($(words $(SCRIPTS)) scripts)"
	@python3 -B -c 'import ast, pathlib, sys; [ast.parse(pathlib.Path(p).read_text(), filename=p) for p in sys.argv[1:]]' \
		config/i3status/*.py productivity/*.py tests/*.py

lint:
	@if command -v shellcheck >/dev/null; then shellcheck -S warning $(SCRIPTS) && echo "lint    ok"; \
	else echo "lint    skipped (shellcheck not installed)"; fi

unit:
	@python3 -B config/i3status/test_bar.py
	@python3 -B productivity/test_desk.py

session:
	@python3 -B -m unittest tests/test_session.py -v

packages:
	@grep -hvE '^\s*(#|$$)' packages/*.txt | while read -r p; do pacman -Si "$$p" >/dev/null 2>&1 || { echo "not in repos: $$p"; exit 1; }; done && echo "packages ok"

dry-run:
	@./install.sh --dry-run >/dev/null && echo "dry-run ok"
