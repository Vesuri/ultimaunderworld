SHELL := /bin/bash
.DEFAULT_GOAL := help
ENV := . amiga/env.sh &&

.PHONY: help verify-input dos-disks check dos-emulator dos-oracle test-dos t-dosbox-tree t-sab-dosbox-tree

help:
	@echo 'make verify-input   verify the staged floppy archive (manifest/originals.sha256)'
	@echo 'make dos-disks      extract the four 1.44 MB images into tmp/dos/disks and verify them'
	@echo 'make check          verify the inputs and the shared toolchain'
	@echo 'make dos-emulator   build the patched reference DOSBox-X (tools/patches/ORDER)'
	@echo 'make dos-oracle     build the unpatched heavy-debug DOSBox-X (single-step tie-breaker)'
	@echo 'make test-dos       the reference tooling checks and their plants'

verify-input:
	@shasum -a 256 -c manifest/originals.sha256

dos-disks:
	@tools/dos_disks.sh

check: verify-input
	@$(ENV) m68k-amiga-elf-gcc --version | head -1
	@$(ENV) python3 -c 'import amigaxdev.dos.mz_info' && echo 'amigaxdev: ok'
	@python3 -I tools/dosbox_x.py
	@command -v 7zz >/dev/null && echo '7zz: ok'

dos-emulator:
	@tools/build_dosbox_x.sh

dos-oracle:
	@tools/build_dosbox_x_debug.sh

# Copied from X-Wing's Makefile at the commit in manifest/references.tsv: each check logs
# to tmp/test/<name>.log and prints one status line.
RUN = @mkdir -p tmp/test; if $(ENV) $(2) > tmp/test/$(1).log 2>&1; then echo "ok    $(1)"; \
	else echo "FAIL  $(1) (tmp/test/$(1).log)"; tail -n 15 tmp/test/$(1).log; exit 1; fi
DOS_TESTS = t-dosbox-tree t-sab-dosbox-tree

test-dos:
	@$(MAKE) -s -k $(DOS_TESTS)

t-dosbox-tree:
	$(call RUN,dosbox-tree,python3 -I tests/test_dosbox_tree.py)
# Plants edit this project's DOSBox-X tree and restore it, so never in parallel with a run.
t-sab-dosbox-tree:
	$(call RUN,sabotage-dosbox-tree,python3 -I tests/test_dosbox_tree.py --sabotage)
