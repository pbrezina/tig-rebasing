PYTHON ?= python3
PREFIX ?= $(HOME)/.config/tig/tig-rebasing

.PHONY: install uninstall check

install:
	$(PYTHON) tools/install.py install --prefix "$(PREFIX)"

uninstall:
	$(PYTHON) tools/install.py uninstall --prefix "$(PREFIX)"

check:
	$(PYTHON) -m tox
