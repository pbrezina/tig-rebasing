PYTHON ?= python3

ifneq ($(origin PREFIX),undefined)
$(error PREFIX is no longer supported; installation uses ~/.config/tig/tig-rebasing)
endif

.PHONY: install uninstall check

install:
	$(PYTHON) tools/install.py install

uninstall:
	$(PYTHON) tools/install.py uninstall

check:
	$(PYTHON) -m tox
