SHELL := /bin/bash
.DEFAULT_GOAL := help
ENV := . amiga/env.sh &&
# Every check and reference run runs at niceness 10, or the caller's if higher; play stays
# at normal priority (AGENTS.md).
NICE = nice -n $$(n=$$(nice); [ $$n -lt 10 ] && echo $$((10 - n)) || echo 0)
# At most a third of the cores at once (AGENTS.md); the checks' own process pools read UW_JOBS.
NCPU := $(shell sysctl -n hw.ncpu 2>/dev/null || nproc)
JOBS ?= $(shell expr $(NCPU) / 3 \| 1)
export UW_JOBS ?= $(JOBS)

.PHONY: help verify-input dos-disks check inspect dos-emulator dos-oracle dos-install dos-configure dos-compare \
	dos-play dos-shell dos-reference dos-run dos-shot test-dos t-dosbox-tree t-sab-dosbox-tree t-sab-inspect t-sab-dos-install \
	t-sab-reference t-sab-seeds t-sab-frame-time dos-frame-time t-sab-image-proof

help:
	@echo 'make verify-input   verify the staged floppy archive (manifest/originals.sha256)'
	@echo 'make dos-disks      extract the four 1.44 MB images into tmp/dos/disks and verify them'
	@echo 'make check          verify the inputs and the shared toolchain'
	@echo 'make inspect        the disk inventory: labels, files, LHA members by two decoders, UW.EXE, census'
	@echo 'make dos-emulator   build the patched reference DOSBox-X (tools/patches/ORDER)'
	@echo 'make dos-oracle     build the unpatched heavy-debug DOSBox-X (single-step tie-breaker)'
	@echo 'make dos-install    run Origin'"'"'s installer by script into tmp/dos/installed/UW, pinned'
	@echo 'make dos-configure  reconfigure a copy for the AdLib: tmp/dos/configured/adlib/UW, pinned'
	@echo 'make dos-compare    which installed files equal an LHA member byte for byte'
	@echo 'make dos-play       play in a window on the persistent tmp/dos/play copy'
	@echo '                    (FRESH=1 starts over, SOUND=sb|adlib, CYCLES=n per ms,'
	@echo '                    FROM=m07-save places that milestone'"'"'s pinned saves first)'
	@echo 'make dos-shell      a DOS prompt in the same play copy'
	@echo 'make dos-reference  every milestone (reference/milestones.csv) against its pins'
	@echo 'make dos-run M=..   one milestone run (several: M="m02-menu m05-level1")'
	@echo 'make dos-shot M=..  the same, with a PNG of each snapshot'
	@echo 'make dos-frame-time the 3D view'"'"'s frame cost at 12000 and 24000 cycles (docs/feasibility.md)'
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

inspect: dos-disks
	@python3 tools/dos_inspect.py

dos-emulator:
	@tools/build_dosbox_x.sh

dos-install: dos-disks
	@python3 tools/dos_reference.py install

dos-configure:
	@python3 tools/dos_reference.py configure

dos-compare:
	@python3 tools/dos_reference.py compare

SOUND ?= sb
PLAY_ARGS = --sound $(SOUND) $(if $(FRESH),--fresh) $(if $(CYCLES),--cycles $(CYCLES)) $(if $(FROM),--from $(FROM))
dos-play:
	@python3 tools/dos_reference.py play $(PLAY_ARGS)

dos-shell:
	@python3 tools/dos_reference.py shell $(PLAY_ARGS)

dos-reference:
	@$(NICE) python3 tools/reference.py

dos-run:
	@test -n "$(M)" || { echo 'usage: make dos-run M=<milestone>'; exit 2; }
	@$(NICE) python3 tools/reference.py $(M)

dos-frame-time:
	@$(NICE) python3 tools/frame_time.py

dos-shot:
	@test -n "$(M)" || { echo 'usage: make dos-shot M=<milestone>'; exit 2; }
	@$(NICE) python3 tools/reference.py --shots $(M)

dos-oracle:
	@tools/build_dosbox_x_debug.sh

# Copied from X-Wing's Makefile at the commit in manifest/references.tsv: each check logs
# to tmp/test/<name>.log and prints one status line.
RUN = @mkdir -p tmp/test; if $(ENV) $(NICE) $(2) > tmp/test/$(1).log 2>&1; then echo "ok    $(1)"; \
	else echo "FAIL  $(1) (tmp/test/$(1).log)"; tail -n 15 tmp/test/$(1).log; exit 1; fi
DOS_TESTS = t-dosbox-tree t-sab-dosbox-tree t-sab-inspect t-sab-dos-install t-sab-reference t-sab-seeds \
	t-sab-frame-time t-sab-image-proof

test-dos:
	@$(MAKE) -s -k $(DOS_TESTS)

t-dosbox-tree:
	$(call RUN,dosbox-tree,python3 -I tests/test_dosbox_tree.py)
# Plants edit this project's DOSBox-X tree and restore it, so never in parallel with a run.
t-sab-dosbox-tree:
	$(call RUN,sabotage-dosbox-tree,python3 -I tests/test_dosbox_tree.py --sabotage)
t-sab-inspect:
	$(call RUN,sabotage-inspect,python3 tests/test_dos_inspect.py)
t-sab-dos-install:
	$(call RUN,sabotage-dos-install,python3 tests/test_dos_install.py)
t-sab-reference:
	$(call RUN,sabotage-reference,python3 tests/test_reference.py)

t-sab-seeds:
	$(call RUN,sabotage-seeds,python3 tests/test_seeds.py)

t-sab-frame-time:
	$(call RUN,sabotage-frame-time,python3 tests/test_frame_time.py)

t-sab-image-proof:
	$(call RUN,sabotage-image-proof,python3 tests/test_image_proof.py)
