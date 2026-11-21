; Copied from Wing Commander 2 src/platform/amiga/amiga_run.s at bd4f356 (manifest/references.tsv).
; The translated program's native stack: amiga_guest_call switches a7 to a
; private stack and enters the guest; plat_exit unwinds back to its caller.
; amiga_guest_start arms the same unwind around rt_start (a loud stop there).

	xdef	amiga_guest_call
	xdef	amiga_guest_start
	xdef	plat_exit
	xref	rt_run_guest
	xref	rt_start

	section	.text,code

; int32_t amiga_guest_call(void *stack_top)
amiga_guest_call:
	movea.l	4(a7),a0
	movem.l	d2-d7/a2-a6,-(a7)
	move.l	a7,saved_sp
	movea.l	a0,a7
	jsr	rt_run_guest
	moveq	#-1,d0
	bra.s	unwind

; int32_t amiga_guest_start(uint8_t *block): rt_start(block) on the caller's stack;
; -1 when it returns, else the plat_exit code of a stop inside it (UW: the launch
; stops loudly before S9a; unwinding to an unset saved_sp took the machine down)
amiga_guest_start:
	movea.l	4(a7),a0
	movem.l	d2-d7/a2-a6,-(a7)
	move.l	a7,saved_sp
	move.l	a0,-(a7)
	jsr	rt_start
	addq.l	#4,a7
	moveq	#-1,d0
	bra.s	unwind

; void plat_exit(int32_t code)
plat_exit:
	move.l	4(a7),d0
unwind:
	movea.l	saved_sp,a7
	movem.l	(a7)+,d2-d7/a2-a6
	rts

	section	.bss,bss
saved_sp:
	ds.l	1
