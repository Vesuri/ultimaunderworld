| Copied from Wing Commander 2 src/platform/amiga/version.s at bd4f356 (manifest/references.tsv).
| AmigaOS version string for Wing Commander 2.
|
| AmigaDOS Version finds this by scanning the load image for the "$VER: "
| marker; no code references it. SHF_GNU_RETAIN keeps the otherwise
| unreferenced section alive through --gc-sections.
|
| Keep the date hardcoded so identical source trees produce identical builds.
	.section .rodata.version,"aR"
	.balign 2
	.asciz "$VER: Ultima Underworld 0.1 (01.12.2026)"
	.balign 2
