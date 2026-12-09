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
	t-sab-reference t-sab-scenes t-sab-seeds t-sab-frame-time dos-frame-time t-sab-image-proof \
	dos-counts map test-map t-map t-sab-map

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
	@echo 'make dos-counts     turning, walking and combat runs with execution counts (the hot loops)'
	@echo 'make map            gate 2: regenerate the map (annotations, docs/external-surface.md, hot-loops.md)'
	@echo 'make test-map       gate 2 over the reference set, then its plants (t-map, t-sab-map)'
	@echo 'make gen            translate the in-scope modules into build/gen (none before S8)'
	@echo 'make gen-check      generated headers, digests and byte-identical regeneration'
	@echo 'make lint           no guest-address names in hand-written code'
	@echo 'make test           lint, decoder, x86 and 68020 differentials, guards, unit tests, host smoke'
	@echo 'make test-sabotage  the plants of the differentials and the smokes'
	@echo 'make host           the host image for Unicorn 68020: build/host/uw.elf'
	@echo 'make test-host      gate 5: host lockstep m01-m05 against the host references, and its plants'
	@echo '                   (each from its save when nothing before it changed; HOST_RESUME= from boot)'
	@echo 'make test-amiga-replay  gate 5: the Amiga replay of m01 and m05 from generated code, and its plant'
	@echo 'make t-resume-plants, t-sab-resume  the resume'"'"'s refusals and its planted saves'
	@echo 'make amiga          the Amiga image amiga/out/Uw.exe; make smoke boots and quits it'
	@echo 'make amiga-play     play it in an FS-UAE window (AMIGA_CPU=68040)'
	@echo 'make test-amiga-speech  the introduction'"'"'s speech on Paula, 68030 preset'
	@echo 'make test-amiga-music   the menu music'"'"'s notes on their timer ticks, cycle-exact 68030'
	@echo 'make test-fm        the FM re-hoster against Nuked OPL on the OPL references (make opl-ref)'
	@echo 'make status         every check (tests/checks.csv): green, red, stale or never'
	@echo 'make check-run      run what is not green and store it (TIER=, NAMES=, FRESH=1)'
	@echo 'make check-audit    re-run stamped green checks from scratch (SAMPLE=3)'
	@echo 'make release        the release archive in dist, audited (clean tree only); release-check audits it again'
	@echo 'make publish        tag the version and publish the archive on GitHub (dry run without PUBLISH=1)'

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

# S7j: the counted runs tools/hot_loops.py reads (the newest hot-<time> set).
dos-counts:
	@$(NICE) python3 tools/reference.py m09-turn m11-walk m20-rat --counts \
		--name hot-$$(date +%Y%m%d-%H%M)

# Gate 2, the map (S7; tests/test_map.py): the VROOMM model, the sweep, the code writes, the
# surface and the hot loops over the reference set; `map` rewrites the generated files.
map:
	@$(NICE) python3 tests/test_map.py --write

test-map:
	@$(MAKE) -s t-map t-sab-map

t-map:
	$(call RUN,map,python3 tests/test_map.py)
# The plants write tmp/sweep-plant only, but read tmp/sweep: after t-map, never beside it.
t-sab-map:
	$(call RUN,sabotage-map,python3 tests/test_map.py --sabotage)

dos-shot:
	@test -n "$(M)" || { echo 'usage: make dos-shot M=<milestone>'; exit 2; }
	@$(NICE) python3 tools/reference.py --shots $(M)

dos-oracle:
	@tools/build_dosbox_x_debug.sh

# Copied from X-Wing's Makefile at the commit in manifest/references.tsv: each check logs
# to tmp/test/<name>.log and prints one status line.
RUN = @mkdir -p tmp/test; if $(ENV) $(NICE) $(2) > tmp/test/$(1).log 2>&1; then echo "ok    $(1)"; \
	else echo "FAIL  $(1) (tmp/test/$(1).log)"; tail -n 15 tmp/test/$(1).log; exit 1; fi
DOS_TESTS = t-dosbox-tree t-sab-dosbox-tree t-sab-inspect t-sab-dos-install t-sab-reference t-sab-scenes t-sab-seeds \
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

t-sab-scenes:
	$(call RUN,sabotage-scenes,python3 tests/test_scenes.py)

t-sab-seeds:
	$(call RUN,sabotage-seeds,python3 tests/test_seeds.py)

t-sab-frame-time:
	$(call RUN,sabotage-frame-time,python3 tests/test_frame_time.py)

t-sab-image-proof:
	$(call RUN,sabotage-image-proof,python3 tests/test_image_proof.py)

# --- The translator, its tests and the builds (Wing Commander 2 bd4f356, docs/upstream.md) ---
.PHONY: gen gen-check lint test test-sabotage host amiga smoke size test-amiga-speech amiga-play perf-freeze perf-turn t-resume-plants t-sab-resume test-amiga-music t-amiga-music

PYTHON ?= python3
gen:
	@$(NICE) $(PYTHON) -m translator.gen

AMIGA_PYLIB ?= $(HOME)/.local/share/amiga/pylib
gen-check:
	@PYTHONPATH="$(AMIGA_PYLIB)" $(NICE) $(PYTHON) -m amigaxdev.x86tr verify .
	@$(NICE) $(PYTHON) -m translator.check gen --regen

lint:
	@$(NICE) $(PYTHON) -m translator.check lint

# Unit tests (docs/upstream.md lists the imported ones not yet here and why).
UNIT_TESTS = test_align test_align_convergence test_amiga_input test_block_boundary \
	test_byteorder_entries test_carry_entries test_compact test_cost_meter \
	test_display_queue test_fixture_inputs test_fm_allocation \
	test_fm_cache test_fm_envelope test_fm_phase test_fm_quality test_fm_render \
	test_gate_runner test_helper_branches test_hunk_size test_joystick_events \
	test_joystick_link test_joystick_replay test_jump_fusion test_key_release \
	test_m68k_assembly test_next_branch test_oracle_boundary test_oracle_exception_writes \
	test_reglive test_rep_lowering test_rep_replay test_replay_chords test_replay_events \
	test_replay_run_isolation test_smc_flow test_sync_set test_irq_footprint test_vga_rows \
	test_irq_ring test_display_palette test_sb_play test_audio test_affected test_irq_cache \
	test_profile_entries test_irq_in_service test_dos_sda test_keyboard_prefix test_dos_search \
	test_key_chords test_far_return_protocol test_host_launch test_interrupt_frame_mask \
	test_mouse_irq test_file_dates test_undefined_flags test_replay_hooks test_profile_tools test_ems
# The unit tests with plants (each takes --sabotage)
SAB_UNIT_TESTS = test_dos_sda test_keyboard_prefix test_dos_search test_key_chords \
	test_far_return_protocol test_host_launch test_interrupt_frame_mask test_file_dates \
	test_replay_hooks test_profile_tools test_ems test_oracle_exception_writes
# The differential corpora: "forms" and "blocks" come from the game's code (S8: UW.EXE and
# both drivers in scope); "space" and "boundary" are synthetic.
X86_SHARDS = forms.0/8 forms.1/8 forms.2/8 forms.3/8 forms.4/8 forms.5/8 forms.6/8 forms.7/8 \
	blocks.0/2 blocks.1/2 space.0/1 boundary.0/1
SHARDS = forms.0/8 forms.1/8 forms.2/8 forms.3/8 forms.4/8 forms.5/8 forms.6/8 forms.7/8 \
	blocks.0/2 blocks.1/2 space.0/1 boundary.0/1
# The program block test in parts (tests/m68k_blocks.py --shard)
BLOCK_SHARDS ?= 8
BLOCK_TESTS = $(foreach k,$(shell seq 0 $$(($(BLOCK_SHARDS)-1))),t-blocks.$(k)-of-$(BLOCK_SHARDS))
TESTS = t-lint t-decode t-guards t-checks t-host-smoke t-tex-fill t-table-fill t-shade-pass t-edge-walk t-view-copy t-compute-contract t-file-buffer $(BLOCK_TESTS) $(subst /,-of-,$(X86_SHARDS:%=t-x86-%)) \
	$(subst /,-of-,$(SHARDS:%=t-m68k-%)) $(UNIT_TESTS:%=t-unit-%)

test: gen-check build/host/uw.elf
	@$(MAKE) -s -k -j$(JOBS) $(TESTS)

SAB_TESTS = t-sab-x86 t-sab-m68k t-sab-host-smoke t-sab-smoke t-sab-irq t-sab-vga-rows \
	t-sab-irq-ring t-sab-amiga-input t-sab-display-queue \
	t-sab-display-palette t-sab-sb-play t-sab-audio t-sab-tex-fill t-sab-table-fill t-sab-shade-pass t-sab-edge-walk t-sab-view-copy t-sab-compute-contract \
	t-sab-file-buffer $(SAB_UNIT_TESTS:%=t-sab-unit-%)
# One at a time: the x86 and 68020 plants each run UW_JOBS processes themselves.
test-sabotage: gen-check build/host/uw.elf
	@$(MAKE) -s -k $(SAB_TESTS)

t-lint:
	$(call RUN,lint,$(PYTHON) -m translator.check lint)
t-decode:
	$(call RUN,decode,$(PYTHON) tests/test_decode.py)
t-blocks.%:
	$(call RUN,blocks.$*,$(PYTHON) tests/m68k_blocks.py --shard $(subst -of-,/,$*))
t-guards:
	$(call RUN,guards,$(PYTHON) tests/test_guards.py)
CORPUS = $(word 1,$(subst ., ,$*))
SHARD = $(subst -of-,/,$(word 2,$(subst ., ,$*)))
t-x86-%:
	$(call RUN,x86-$*,$(PYTHON) tests/x86_diff.py --only $(CORPUS) --shard $(SHARD))
t-m68k-%:
	$(call RUN,m68k-$*,$(PYTHON) tests/m68k_diff.py --only $(CORPUS) --shard $(SHARD))
# its x86 side is reused by the sabotage plants (tests/m68k_sabotage.py)
t-m68k-boundary.0-of-1:
	$(call RUN,m68k-boundary.0-of-1,$(PYTHON) tests/m68k_diff.py --only boundary --shard 0/1 \
		--record tmp/test/x86-side-boundary.pkl)
t-unit-%:
	$(call RUN,$*,$(PYTHON) tests/$*.py)
t-sab-unit-%:
	$(call RUN,sabotage-$*,$(PYTHON) tests/$*.py --sabotage)
t-sab-x86:
	$(call RUN,sabotage-x86,$(PYTHON) tests/x86_sabotage.py)
t-sab-m68k:
	$(call RUN,sabotage-m68k,$(PYTHON) tests/m68k_sabotage.py)
t-sab-irq:
	$(call RUN,sabotage-irq,$(PYTHON) tests/test_irq_footprint.py --sabotage)
t-sab-vga-rows:
	$(call RUN,sabotage-vga-rows,$(PYTHON) tests/test_vga_rows.py --sabotage)
t-sab-irq-ring:
	$(call RUN,sabotage-irq-ring,$(PYTHON) tests/test_irq_ring.py --sabotage)
t-sab-amiga-input:
	$(call RUN,sabotage-amiga-input,$(PYTHON) tests/test_amiga_input.py --sabotage)
t-sab-display-queue:
	$(call RUN,sabotage-display-queue,$(PYTHON) tests/test_display_queue.py --sabotage)
t-sab-display-palette:
	$(call RUN,sabotage-display-palette,$(PYTHON) tests/test_display_palette.py --sabotage)
t-sab-sb-play:
	$(call RUN,sabotage-sb-play,$(PYTHON) tests/test_sb_play.py --sabotage)
t-sab-audio:
	$(call RUN,sabotage-audio,$(PYTHON) tests/test_audio.py --sabotage)
# The read-ahead for the game's files (src/platform/amiga/file_buffer.c; X-Wing
# 00183a9) against a memory file with dos.library's semantics.
t-file-buffer:
	$(call RUN,file-buffer,$(PYTHON) tests/test_file_buffer.py)
t-sab-file-buffer:
	$(call RUN,sabotage-file-buffer,$(PYTHON) tests/test_file_buffer.py --sabotage)
# The polygon fillers' scanline loops as whole-routine natives (annotations/hle.csv
# tex_fill, table_fill, continuation endpoints at their edge calls;
# src/runtime/compute_tex_fill.s, compute_table_fill.s): the original under
# tools/compute_oracle.py (the patched operands exempt from the entry boundary) to the
# first endpoint or the loop head against the native, on its recorded entries
# (tools/native_entries.py) and synthetic polygons and declines; the plants in its source.
t-tex-fill:
	$(call RUN,tex-fill,$(PYTHON) tests/test_tex_fill.py)
t-sab-tex-fill:
	$(call RUN,sabotage-tex-fill,$(PYTHON) tests/test_tex_fill.py --sabotage)
t-table-fill:
	$(call RUN,table-fill,$(PYTHON) tests/test_table_fill.py)
t-sab-table-fill:
	$(call RUN,sabotage-table-fill,$(PYTHON) tests/test_table_fill.py --sabotage)
# The shading pass as a whole-routine native (annotations/hle.csv shade_pass, a range from
# its RET below the entry; src/runtime/compute_shade_pass.s): the original under
# tools/compute_oracle.py to the RET or the loop head against the native, on its recorded
# entries and synthetic record lists, declines and divide errors; the plants in its source.
t-shade-pass:
	$(call RUN,shade-pass,$(PYTHON) tests/test_shade_pass.py)
t-sab-shade-pass:
	$(call RUN,sabotage-shade-pass,$(PYTHON) tests/test_shade_pass.py --sabotage)
# The shaded polygon's edge walk as a native (annotations/hle.csv edge_walk, to the CALL of
# the shading pass; src/runtime/compute_edge_walk.s): the original under
# tools/compute_oracle.py to that CALL against the native, on its recorded entries and
# synthetic polygons and declines; the plants in its source.
t-edge-walk:
	$(call RUN,edge-walk,$(PYTHON) tests/test_edge_walk.py)
t-sab-edge-walk:
	$(call RUN,sabotage-edge-walk,$(PYTHON) tests/test_edge_walk.py --sabotage)
# The 3D view's copy to the shown page as a native (annotations/hle.csv view_copy, ports
# 3C5h; src/runtime/compute_view_copy.s): the original under tools/compute_oracle.py with
# its unchained VGA model against the native, the planes, marks and map mask included.
t-view-copy:
	$(call RUN,view-copy,$(PYTHON) tests/test_view_copy.py)
t-sab-view-copy:
	$(call RUN,sabotage-view-copy,$(PYTHON) tests/test_view_copy.py --sabotage)
# Compute-row admission (translator/compute.py validate; SWOTL's cases and UW's port rule).
t-compute-contract:
	$(call RUN,compute-contract,$(PYTHON) tests/test_compute_contract.py)
t-sab-compute-contract:
	$(call RUN,sabotage-compute-contract,$(PYTHON) tests/test_compute_contract.py --sabotage)

# Gate 5 (S9a): host lockstep against the synced host references (tools/reference.py --host,
# recorded once with the poll points of tests/sync-set.csv), one run per milestone, in
# parallel; the monitor and dead-stack plants at the shortest milestone where each fires.
HOST_MILESTONES = m01-title m02-menu m03-chargen m04-character m05-level1 m06-options m07-save \
	m08-load m09-turn m43-resave m44-tab m45-bash
HOST_PLANTS_m01-title = irq-save,dead-rmw,irq-footprint,irq-sync,irq-bounds,irq-far,present-rect,ems-written,ems-load,ems-wrote,int-short,limit,keyon,overlay,stall
HOST_PLANTS_m05-level1 = irq-stale,present-cell,vga-inline,vga-run,view-copy
HOST_PLANTS_m07-save = write
# Each milestone resumes from its save (tests/host_resume.py, docs/translator-design.md
# Resume: at the step its own keys begin, tmp/resume) when nothing that ran before the
# save changed, else runs from boot and saves anew; HOST_RESUME= runs every one from boot.
HOST_RESUME ?= --resume
t-host-%:
	$(call RUN,host-$*,$(PYTHON) tests/host_run.py --milestone $* $(HOST_RESUME))
	@$(PYTHON) tools/affected.py record $*
# The resume's controls: changes to what ran before a save are refused and others are
# not (on the save, no host run); a resume with a guest byte flipped or the EMS mappings
# left out fails (a planted run need not reach the milestone: PLANT_TIMEOUT seconds).
RESUME_MILESTONE = m03-chargen
PLANT_TIMEOUT    = 900
t-resume-plants: t-host-$(RESUME_MILESTONE)
	$(call RUN,resume-plants,$(PYTHON) tests/host_run.py --milestone $(RESUME_MILESTONE) --resume-plants)
t-sab-resume: t-host-$(RESUME_MILESTONE)
	@mkdir -p tmp/test; for p in guest ems; do \
		log=tmp/test/sabotage-resume-$$p.log; \
		if $(ENV) $(NICE) $(PYTHON) tests/host_run.py --milestone $(RESUME_MILESTONE) --resume-plant $$p \
			--timeout $(PLANT_TIMEOUT) > $$log 2>&1; then echo "FAIL  plant $$p not caught ($$log)"; exit 1; \
		elif grep -q "^resume: at " $$log && grep -q "^host run to .*: FAIL" $$log; then \
			echo "ok    plant $$p caught: $$(grep -v '^resume:' $$log | grep -m1 -E 'differ|not reached|stopped early|service')"; \
		else echo "FAIL  plant $$p: not resumed or no failure ($$log)"; tail -n 5 $$log; exit 1; fi; done
t-sab-host-%:
	$(call RUN,sabotage-host-$*,$(PYTHON) tests/host_run.py --milestone $* --sabotage --plants $(HOST_PLANTS_$*))
# Gate 5 (S9b): the Amiga diagnostic replay (tests/amiga_replay.py) on FS-UAE's 68030, the
# image generated code only, against the host references: registers, RAM, DAC, shown pixels
# and the service history at the milestone; its plant expects the second SB block one byte
# longer and must stop on it.
AMIGA_REPLAY_MILESTONES = m01-title m05-level1
t-amiga-replay-%:
	$(call RUN,amiga-replay-$*,AMIGA_CPU=68030 $(PYTHON) tests/amiga_replay.py --milestone $*)
t-sab-amiga-replay-m01-title:
	@mkdir -p tmp/test; log=tmp/test/sabotage-amiga-replay-m01-title.log; \
	if $(ENV) AMIGA_CPU=68030 $(NICE) $(PYTHON) tests/amiga_replay.py --milestone m01-title --sabotage sb-block > $$log 2>&1; \
	then echo "FAIL  plant sb-block not caught ($$log)"; exit 1; \
	elif grep -q '"replay SB block differs' $$log; then echo "ok    plant sb-block caught"; \
	else echo "FAIL  plant sb-block: another failure ($$log)"; tail -n 5 $$log; exit 1; fi
test-amiga-replay:
	@$(MAKE) -s -k $(AMIGA_REPLAY_MILESTONES:%=t-amiga-replay-%) t-sab-amiga-replay-m01-title
test-host: host
	@$(MAKE) -s -k -j$(JOBS) $(HOST_MILESTONES:%=t-host-%) t-sab-host-m01-title t-sab-host-m05-level1 t-sab-host-m07-save
# Change-scoped verification (tools/affected.py): the host milestones whose reference ran a
# guest label whose generated text changed since that milestone last passed (or whose other
# inputs changed), and the block differential on the changed labels the corpus executed.
# (build/gen current by its inputs digests; the regeneration check is gen-check's)
affected:
	@$(NICE) $(PYTHON) -m translator.check gen
	@$(NICE) $(PYTHON) tools/affected.py plan
test-affected: host
	@goals=$$($(PYTHON) tools/affected.py plan --make) || exit 1; \
	if [ -n "$$goals" ]; then $(MAKE) -s -k -j$(JOBS) $$goals; else echo "affected: nothing to run"; fi
t-blocks-affected:
	$(call RUN,blocks-affected,$(PYTHON) tests/m68k_blocks.py --only $$(cat tmp/checks/affected/blocks.txt))

# The host image: the generated program and the runtime for Unicorn 68020 (tests/host_run.py).
AMIGA_TOOLCHAIN ?= $(HOME)/.local/opt
VASM     ?= $(HOME)/.local/vasmm68k_mot
CROSS    = $(AMIGA_TOOLCHAIN)/bin/m68k-amiga-elf-
VASMELF  = $(VASM) -quiet -m68020 -Felf -x -nowarn=62
# One section per function and object: the resume's fingerprints (tests/host_resume.py)
# compare what ran before a save by input section (the link map's). The C objects depend on this file,
# so a flag change rebuilds them.
RT_CFLAGS = -m68020 -O2 -ffreestanding -nostdlib -fomit-frame-pointer \
	-fno-tree-loop-distribute-patterns -Wall -Wextra -Werror -Isrc/runtime -DUW_SYNC \
	-ffunction-sections -fdata-sections
RUNTIME_C = $(wildcard src/runtime/*.c)
RUNTIME_S = $(wildcard src/runtime/compute_*.s)
HOST_OBJ = build/host/host_s.o build/host/host.o build/host/rt_entry.o \
	$(patsubst src/runtime/%.s,build/host/%.o,$(RUNTIME_S)) \
	$(patsubst src/runtime/%.c,build/host/%.o,$(RUNTIME_C)) build/host/program.o

build/host/program.o: build/gen/program.s $(wildcard build/gen/*.s)
	@mkdir -p $(dir $@)
	cd build/gen && $(VASMELF) -DUW_SYNC=1 -o ../host/program.o program.s
build/host/rt_entry.o: src/runtime/rt_entry.s
	@mkdir -p $(dir $@)
	$(VASMELF) -Isrc/runtime -o $@ $<
# the host image is a sync build: the natives' sync form too (annotations/hle.csv sync)
build/host/compute_%.o: src/runtime/compute_%.s build/gen/equates.i
	@mkdir -p $(dir $@)
	$(VASMELF) -DUW_SYNC=1 -Ibuild/gen -o $@ $<
build/host/host_s.o: src/platform/host/host.s
	@mkdir -p $(dir $@)
	$(VASMELF) -o $@ $<
build/host/host.o: src/platform/host/host.c src/runtime/runtime.h src/runtime/platform.h Makefile
	@mkdir -p $(dir $@)
	$(CROSS)gcc $(RT_CFLAGS) -c -o $@ $<
build/host/%.o: src/runtime/%.c src/runtime/runtime.h src/runtime/platform.h Makefile
	@mkdir -p $(dir $@)
	$(CROSS)gcc $(RT_CFLAGS) -c -o $@ $<
build/host/uw.elf: $(HOST_OBJ)
	$(CROSS)ld -Ttext=0x10000 -e _start -Map=$(@:.elf=.map) -o $@ $(HOST_OBJ)

host: gen-check build/host/uw.elf

amiga: gen-check
	@$(ENV) $(MAKE) -C amiga

GATE_LAUNCH = $(PYTHON) "$(CURDIR)/tools/gate_launch.py"
smoke: amiga
	@$(ENV) $(NICE) $(GATE_LAUNCH) amiga/debug.sh "" "$(CURDIR)/amiga/diag_smoke.gdb" | grep '^UW_SMOKE_OK'

# Play the port in an FS-UAE window (S11f): the production image on the pinned install, at
# normal priority (interactive play); AMIGA_CPU=68030/68040/68060 picks the shared preset,
# UW_ARGS passes the program's arguments (amiga/run.sh).
amiga-play: amiga
	@$(ENV) amiga/run.sh

# The introduction's speech on Paula (S11e): the production image on the 68030 preset into
# the narration, every DSP block played, its samples in Chip, the speaker on.
test-amiga-speech: amiga
	@$(ENV) $(NICE) $(PYTHON) tests/amiga_speech.py
test-amiga-music: amiga
	@$(ENV) $(NICE) $(PYTHON) tests/amiga_music.py
t-amiga-music: test-amiga-music

# The turning bench (docs/open-work.md, Speed; tools/ab_runs.py turn): freeze the built tree
# as an arm (ARM=tmp/s13/arms/NAME, a new directory), then run the arms interleaved on the
# cycle-exact 68030, RUNS each (SESSION=tmp/s13/NAME, ARMS="arm1 arm2").
RUNS ?= 2
perf-freeze: amiga host
	@test -n "$(ARM)" || { echo "ARM=directory to freeze into"; exit 1; }
	@$(PYTHON) tools/ab_runs.py freeze "$(ARM)"
perf-turn:
	@test -n "$(SESSION)" -a -n "$(ARMS)" || { echo "SESSION=directory ARMS=\"arm...\""; exit 1; }
	@$(ENV) $(NICE) $(PYTHON) tools/ab_runs.py turn "$(SESSION)" $(ARMS) --runs $(RUNS)

# AdLib FM on Paula (S11c), from WC2's Makefile (bd4f356): the re-hoster
# (src/platform/amiga/fm_paula.c) on the OPL logs of the references recorded with
# tools/reference.py --opl --name opl (trace/opl.csv), checked against Nuked OPL from the
# DOSBox-X tree (tools/build_dosbox_x.sh links tools/vendor/dosbox-x).
NUKED = tools/vendor/dosbox-x/src/hardware
FM_MILESTONES = m02-menu m05-level1 m16-cutscene m20-rat
FM_OPL = ref/dosbox/runs/opl-$(1)/trace/opl.csv
build/tools/fm_check: tools/fm_check.cpp src/platform/amiga/fm_paula.c src/platform/amiga/fm_paula.h
	mkdir -p build/tools
	cc -O2 -std=c99 -Wall -Wextra -Werror -c -o build/tools/fm_paula.o src/platform/amiga/fm_paula.c
	c++ -O2 -std=c++17 -Isrc/platform/amiga -I$(NUKED) -o $@ $< build/tools/fm_paula.o $(NUKED)/nukedopl.cpp
opl-ref:
	$(NICE) $(PYTHON) tools/reference.py --opl --name opl $(FM_MILESTONES) --jobs $(JOBS)
t-fm-paula-%: build/tools/fm_check
	@mkdir -p tmp/sound
	$(call RUN,fm-paula-$*,build/tools/fm_check $(call FM_OPL,$*) tmp/sound/$*-paula.wav)
test-fm:
	@$(MAKE) -s -k -j$(JOBS) $(FM_MILESTONES:%=t-fm-paula-%) t-sab-fm-paula
t-sab-fm-paula: build/tools/fm_check
	$(call RUN,sabotage-fm-paula,sh -c 'for s in pitch level; do \
		! build/tools/fm_check $(call FM_OPL,m02-menu) tmp/test/fm-sabotage.wav --sabotage $$s || exit 1; done')

size: amiga
	@$(PYTHON) tools/hunk_size.py amiga/out/Uw.exe
t-host-smoke: build/host/uw.elf
	$(call RUN,host-smoke,$(PYTHON) tests/host_smoke.py)
t-sab-host-smoke: build/host/uw.elf
	$(call RUN,sabotage-host-smoke,$(PYTHON) tests/host_smoke.py --sabotage)
t-sab-smoke:
	$(call RUN,sabotage-smoke,$(PYTHON) tests/test_amiga_smoke.py)
t-checks:
	$(call RUN,checks,$(PYTHON) tests/test_checks.py)

# The tiered check runner (tools/checks.py, tests/checks.csv; port plan rule 6): stored
# results by input hash. TIER=0 or 1 limits a run; NAMES= picks checks; FRESH=1 ignores the
# store. Tier 2 (phase gates, releases): make check-run FRESH=1, then make check-audit.
.PHONY: status check-run check-audit print-checks
status:
	@$(PYTHON) tools/checks.py status $(if $(TIER),--tier $(TIER))
check-run: gen-check build/host/uw.elf
	@$(NICE) $(PYTHON) tools/checks.py run $(if $(TIER),--tier $(TIER)) $(if $(FRESH),--fresh) $(NAMES)
check-audit: gen-check build/host/uw.elf
	@$(NICE) $(PYTHON) tools/checks.py audit --sample $(or $(SAMPLE),3)
# Every check target the Makefile runs (tests/test_checks.py holds the registry to it).
print-checks:
	@echo $(TESTS) $(SAB_TESTS) $(DOS_TESTS) t-map t-sab-map $(HOST_MILESTONES:%=t-host-%) t-sab-host-m01-title t-sab-host-m05-level1 t-sab-host-m07-save \
		t-resume-plants t-sab-resume $(AMIGA_REPLAY_MILESTONES:%=t-amiga-replay-%) t-sab-amiga-replay-m01-title t-amiga-music $(FM_MILESTONES:%=t-fm-paula-%) t-sab-fm-paula

# --- The release (S12: the 0.1 pre-alpha; docs/release.md, docs/whdload.md) ---
# Adapted from X-Wing's Makefile at 871ea0a and Wing Commander 2's at bd4f356
# (manifest/references.tsv). The checks of this block are listed by print-release-checks,
# a prerequisite of print-checks, so tests/checks.csv stays held to the Makefile.
.PHONY: amiga-release amiga-diag whdload install-data test-install-data test-whdload test-release-installer \
	release release-check release-repro publish print-release-checks t-install-data t-sab-install-data \
	t-install-data-amiga t-sab-release t-whdload t-sab-whdload t-release-installer t-sab-release-installer \
	t-whdload-save t-sab-whdload-save t-whdload-matrix t-release-workbench t-sab-release-workbench
RELEASE_TESTS = t-install-data t-sab-install-data t-install-data-amiga t-sab-release t-whdload t-sab-whdload \
	t-release-installer t-sab-release-installer t-whdload-save t-sab-whdload-save t-whdload-matrix \
	t-release-workbench t-sab-release-workbench
print-checks: print-release-checks
print-release-checks:
	@echo $(RELEASE_TESTS)

# The release image: RELEASE=1 (the player's options only, amiga_platform.c) in its own
# build directory, stripped to amiga/out/Uw-release.exe; hunk_size.py checks that no symbol
# or debug record remains and every loadable record equals the unstripped build.
amiga-release: gen-check
	mkdir -p build/amiga-release && ln -sf ../../amiga/Makefile build/amiga-release/Makefile
	@$(ENV) $(MAKE) -C build/amiga-release REPO=../.. RELEASE=1
	@$(ENV) elf2hunk build/amiga-release/out/Uw.elf amiga/out/Uw-release.exe -s
	$(PYTHON) tools/hunk_size.py --release-of build/amiga-release/out/Uw.exe amiga/out/Uw-release.exe
# The production image stripped, with its diagnostic arguments (KEYS), for the scripted
# WHDLoad runs (KeysTest.slave; Wing Commander 2's 1d4d5e6; never packaged).
amiga-diag: amiga
	@$(ENV) elf2hunk amiga/out/Uw.elf amiga/out/Uw-diag.exe -s
whdload:
	@$(ENV) $(MAKE) -s -C whdload all test smoke boot-test load-test memfree keys-test keys-memfree
install-data:
	@$(ENV) $(MAKE) -s -C tools/install-data all plant amiga

# The installer helper (tools/install-data/README.md): host installs from the images and
# the copied files equal tmp/dos/installed/UW, refusals; its plants (CRC-16, LHA header and
# method, the stream); the 68020 helper in FS-UAE on the images.
test-install-data:
	@$(MAKE) -s t-install-data t-sab-install-data t-install-data-amiga
t-install-data: install-data
	$(call RUN,install-data,python3 tools/install-data/test_install.py build/install-data/UltimaUnderworldInstallData)
t-sab-install-data: install-data
	$(call RUN,sabotage-install-data,python3 tools/install-data/test_install.py --sabotage \
		build/install-data/UltimaUnderworldInstallData build/install-data/plant/UltimaUnderworldInstallData)
t-install-data-amiga: install-data
	$(call RUN,install-data-amiga,python3 tools/install-data/test_amiga.py build/install-data/UltimaUnderworldInstallData.exe)
# The release audit's plants (tools/test_release_audit.py): on a stand-in executable until
# the release image is built; release-check audits the real archive.
t-sab-release: whdload install-data
	$(call RUN,sabotage-release,python3 tools/test_release_audit.py)
# The slave (tools/test_whdload.py): smoke, boot, and load with the helper as the loaded
# program (a HUNK file the slave's loader takes like any other); test-whdload loads and runs
# the release image. 
t-whdload: whdload install-data
	$(call RUN,whdload,bash -c 'for m in smoke boot load; do python3 tools/test_whdload.py --mode $$m \
		--exe build/install-data/UltimaUnderworldInstallData.exe || exit 1; done')
t-sab-whdload: whdload install-data amiga-release
	$(call RUN,sabotage-whdload,python3 tools/test_whdload.py --sabotage --exe build/install-data/UltimaUnderworldInstallData.exe)
test-whdload: whdload amiga-release
	@$(ENV) for m in smoke boot load run; do $(NICE) python3 tools/test_whdload.py --mode $$m || exit 1; done
# A game saved and loaded under WHDLoad (tools/test_whdload_save.py): the diagnostic image
# under KeysTest.slave, m07's save then m08's load; its plant, a drawer without the save
# directories, must fail.
t-whdload-save: whdload amiga-diag
	$(call RUN,whdload-save,python3 tools/test_whdload_save.py)
t-sab-whdload-save: whdload amiga-diag
	$(call RUN,sabotage-whdload-save,python3 tools/test_whdload_save.py --sabotage)
# The release matrix's CPU and WHDLoad option rows (plan rule 12; X-Wing b731484): the
# release image under the release slave on each CPU preset, PreLoad off and NTSC.
# Double-quoted: the rows go inside the single-quoted bash -c script below.
WHDLOAD_MATRIX = "" "--setup a1200-030 --whdload-mmu" "--setup a1200-040" "--setup a1200-060" \
	"--no-preload" "--ntsc"
t-whdload-matrix: whdload amiga-release
	$(call RUN,whdload-matrix,bash -c 'for o in $(WHDLOAD_MATRIX); do python3 tools/test_whdload.py --mode run $$o \
		|| exit 1; done')
# The Workbench start (X-Wing's test-release-workbench): the drawer Installer 43 installs
# from the release files, its icon, a tool icon, the refusals and the Shell arguments
# (amiga/workbench_check.sh, amiga/workbench.gdb.in); UW_WB_PLANT=1 inverts each case.
RELEASE_INSTALLED = tmp/release-installed
t-release-workbench: amiga amiga-release whdload install-data
	@rm -rf "$(RELEASE_INSTALLED)" && mkdir -p "$(RELEASE_INSTALLED)"
	$(call RUN,release-installed,python3 tools/test_release_installer.py fresh --keep "$(RELEASE_INSTALLED)/UltimaUnderworld")
	$(call RUN,release-workbench,bash amiga/workbench_check.sh "$(RELEASE_INSTALLED)/UltimaUnderworld")
t-sab-release-workbench: amiga amiga-release whdload install-data
	@rm -rf "$(RELEASE_INSTALLED)" && mkdir -p "$(RELEASE_INSTALLED)"
	$(call RUN,release-installed,python3 tools/test_release_installer.py fresh --keep "$(RELEASE_INSTALLED)/UltimaUnderworld")
	$(call RUN,sabotage-release-workbench,env UW_WB_PLANT=1 bash amiga/workbench_check.sh "$(RELEASE_INSTALLED)/UltimaUnderworld")
# Installer 43 on release/Install (tools/test_release_installer.py): every mode, with the
# helper standing in for the game executable until the release image is built
# (test-release-installer installs the real one).
t-release-installer: whdload install-data
	$(call RUN,release-installer,python3 tools/test_release_installer.py --exe build/install-data/UltimaUnderworldInstallData.exe)
t-sab-release-installer: whdload install-data
	$(call RUN,sabotage-release-installer,python3 tools/test_release_installer.py --sabotage \
		--exe build/install-data/UltimaUnderworldInstallData.exe)
test-release-installer: whdload install-data amiga-release
	@$(ENV) $(NICE) python3 tools/test_release_installer.py

# The archive, from committed sources only; never a diagnostic build.
RELEASE_ARCHIVE = dist/UltimaUnderworld-$$(cat VERSION).lha
release:
	@git diff --quiet HEAD || { echo "release needs a clean tree: commit or stash first"; exit 1; }
	$(MAKE) amiga-release whdload install-data
	mkdir -p dist
	@$(ENV) $(PYTHON) tools/package_release.py amiga/out/Uw-release.exe dist
	@$(ENV) $(NICE) $(PYTHON) tools/check_release.py $(RELEASE_ARCHIVE)
	cd dist && shasum -a 256 "UltimaUnderworld-$$(cat ../VERSION).lha" > "UltimaUnderworld-$$(cat ../VERSION).lha.sha256"
release-check:
	@$(ENV) $(NICE) $(PYTHON) tools/check_release.py $(RELEASE_ARCHIVE)
# Publish the archive as GitHub release <version> (docs/release.md, "Publishing"; X-Wing's
# at 149d927): a dry run; PUBLISH=1 publishes. The build outputs are remade at HEAD and the
# archive must equal them, so the tag names a commit that builds it.
publish:
	@git diff --quiet HEAD || { echo "publish needs a clean tree: commit or stash first"; exit 1; }
	$(MAKE) amiga-release whdload install-data
	@$(ENV) $(NICE) $(PYTHON) tools/check_release.py $(RELEASE_ARCHIVE)
	cd dist && shasum -a 256 -c "UltimaUnderworld-$$(cat ../VERSION).lha.sha256"
	@$(ENV) PUBLISH=$(PUBLISH) $(PYTHON) tools/publish_release.py
# Reproducible: a second build from scratch in its own directory gives the same stripped image.
release-repro: amiga-release
	mkdir -p build/amiga-release-2/obj && ln -sf ../../amiga/Makefile build/amiga-release-2/Makefile
	@$(ENV) $(MAKE) -C build/amiga-release-2 REPO=../.. RELEASE=1 -B
	@$(ENV) elf2hunk build/amiga-release-2/out/Uw.elf build/amiga-release-2/out/Uw-release.exe -s
	cmp amiga/out/Uw-release.exe build/amiga-release-2/out/Uw-release.exe
