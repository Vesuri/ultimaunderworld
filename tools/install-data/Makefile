# Adapted from Wing Commander 2 tools/install-data/Makefile at bd4f356 (manifest/references.tsv).
# Run from anywhere: make -C tools/install-data [all|amiga|plant|test]
# Source amiga/env.sh before building the Amiga binary.
# io*, sha256*, start.s, COPYING.LIB: AmigaXDev install-data as Wing Commander 2 vendors
# it, unchanged and pinned in vendored.sha256. hashes.h: generated from manifest/*.sha256.
ROOT := ../..
BUILD ?= $(ROOT)/build/install-data
CC ?= cc
CFLAGS ?= -O2 -g
WARN = -std=c99 -Wall -Wextra -Werror
SOURCES = install.c sha256.c
HEADERS = io.h sha256.h install_config.h $(BUILD)/hashes.h
AMIGA_CC = m68k-amiga-elf-gcc
AMIGA_NM = $(dir $(shell command -v $(AMIGA_CC)))../m68k-amiga-elf/bin/nm
# 68020 like the game: 32-bit divide in the FAT12 reader, no libgcc.
AMIGA_FLAGS = -std=c99 -O2 -g -m68020 -msoft-float -nostdlib -fno-builtin -fno-tree-loop-distribute-patterns -fstack-usage -Wall -Wextra -Werror -Wno-volatile-register-var -DINSTALL_AMIGA -I$(BUILD)
.PHONY: all amiga plant test pinned
all: pinned $(BUILD)/UltimaUnderworldInstallData
pinned:
	@shasum -a 256 -c --quiet vendored.sha256
$(BUILD) $(BUILD)/plant:
	mkdir -p $@
$(BUILD)/hashes.h: hashes.py $(ROOT)/manifest/dos-disk-files.sha256 $(ROOT)/manifest/dos-installed.sha256 | $(BUILD)
	python3 hashes.py $@
$(BUILD)/UltimaUnderworldInstallData: $(SOURCES) io_unix.c $(HEADERS) | $(BUILD)
	$(CC) $(CFLAGS) $(WARN) -I$(BUILD) $(SOURCES) io_unix.c -o $@
# The plant build (test_install.py --sabotage): the SHA-256 gates off, so a damaged
# member must be refused by the CRC-16 and format gates alone. Never packaged.
plant: pinned $(BUILD)/plant/UltimaUnderworldInstallData
$(BUILD)/plant/UltimaUnderworldInstallData: $(SOURCES) io_unix.c $(HEADERS) | $(BUILD)/plant
	$(CC) $(CFLAGS) $(WARN) -DINSTALL_PLANT_NO_SHA -I$(BUILD) $(SOURCES) io_unix.c -o $@
amiga: pinned $(BUILD)/UltimaUnderworldInstallData.exe
$(BUILD)/install.o: install.c $(HEADERS) Makefile | $(BUILD)
	$(AMIGA_CC) $(AMIGA_FLAGS) -c $< -o $@
$(BUILD)/sha256.o: sha256.c sha256.h io.h Makefile | $(BUILD)
	$(AMIGA_CC) $(AMIGA_FLAGS) -c $< -o $@
$(BUILD)/io_amiga.o: io_amiga.c io.h install_config.h Makefile | $(BUILD)
	$(AMIGA_CC) $(AMIGA_FLAGS) -I. -c $< -o $@
$(BUILD)/start.o: start.s | $(BUILD)
	$(AMIGA_CC) -m68020 -c $< -o $@
$(BUILD)/UltimaUnderworldInstallData.elf: $(BUILD)/start.o $(BUILD)/install.o $(BUILD)/sha256.o $(BUILD)/io_amiga.o
	$(AMIGA_CC) -nostdlib -m68020 -Wl,--emit-relocs,-Ttext=0,-e,_start,-Map=$(BUILD)/UltimaUnderworldInstallData.map $^ -o $@
	$(AMIGA_NM) -u $@ > $(BUILD)/undefined.txt
	@test ! -s $(BUILD)/undefined.txt
$(BUILD)/UltimaUnderworldInstallData.exe: $(BUILD)/UltimaUnderworldInstallData.elf
	elf2hunk $< $@ -s
test: all plant
	python3 test_install.py $(BUILD)/UltimaUnderworldInstallData
	python3 test_install.py --sabotage $(BUILD)/UltimaUnderworldInstallData $(BUILD)/plant/UltimaUnderworldInstallData
