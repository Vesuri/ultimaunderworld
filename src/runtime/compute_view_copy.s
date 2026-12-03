; Native compute row (annotations/hle.csv kind compute, resume continue, ports 3C5h; the
; contract of docs/native-compute.md, tools/compute_oracle.py), on the generated
; state-block equates; the form of X-Wing's src/runtime/compute_*.s at b7314849. Owner decision 2026-12-02
; (docs/design.md, "S13 speed items"): the renderer's hot loops as natives.
;
; rt_hle_view_copy: UW.EXE+01496..+014D8, the row loop of the 3D view's copy to the shown
; page (UW.EXE+0145D, through the thunk at +2101E), to its continuation at +014DA (CLI).
; Each pass: CX = SS:[2BP + 95Eh], the row's offset in DS; for the map masks 8, 2, 4
; and 1 (OUT DX,AL, DX 3C5h), DI = BX, SI = CX + 3, 1, 2, 0 and CALL +014EC, the
; self-modified run of n MOVSB/ADD SI,3 pairs ended by the RET +01454 planted
; (annotations/self-modifying.csv); BX += 80; BP - 1; on while BP > SS:[3DF8h]
; (signed). The pairs are matched from guest RAM as the generated walk's run matches
; them (translator/smc.py vga_run), so the native runs the cells' own instructions.
; The four plane passes store plane p of offsets BX .. BX + n - 1 from DS:[CX + p + 4j]:
; in the planes (rt_vga_planes, plane p of offset a at 4a + p) one ascending run of 4n
; bytes at 4 BX from DS:[CX], copied here a long at a time, with the generated store's
; bookkeeping (rt_vga_blocks for each group of 8 offsets written, rt_vga_dirty).
; Left as the original leaves them: AL 1 (AH kept), DX, CX the last row's, SI CX + 4n,
; DI the last BX + n, BX + 80 a row, BP the first that ended the loop, the flags of the
; last CMP (all live at the continuation: its RETF), the last CALL's return IP
; (0BCDh) at SS:[SP - 2], and the map mask 1, written once through rt_out8 (the port
; write a declared port makes, compute.port_write).
; Declined (d7 = 0) before any write: TF or DF set; ES not A000h; DS's 64 KiB meeting the
; window (as vga_run); DX not 3C5h; the write logic not a plain store (rt_vga_fast) or
; no planes; the sequencer index not 2 (the map mask); SP 1 (the return IP would wrap);
; the cells not n pairs then RET (n up to the region's 80); BP above 7B50h (the table
; word's offset would wrap, or BP's top bit lost by its SHL) or the limit below -1 (BP
; would turn negative); with n > 0, a row's DI run past 10000h or its SI run past
; 10000h (the original's offsets wrap there).
;
; ABI (docs/native-compute.md): d0-d3 AX CX DX BX, d4/d5 SP/BP xor 7FFFh,
; a4/a5 SI/DI, a1/a2/a3 ES/SS/DS bases, a6 TOP (guest byte L at TOP - L);
; d6.l = CS at entry; d6, d7, a0 scratch.

	include	"equates.i"

	xdef	rt_hle_view_copy
	xref	rt_vga_fast,rt_vga_planes,rt_vga_regs,rt_vga_blocks,rt_vga_dirty,rt_out8

	section	.text,code

VC_CELLS	equ	$0bec		; the run's first pair (UW.EXE+014EC)
VC_PAIRS	equ	80		; the region's pairs (+014EC..+0162B; its RET +0162C)
VC_TABLE	equ	$095e		; the row table in SS
VC_LIMIT	equ	$3df8		; the loop's limit in SS
VC_PAIR		equ	$03c683a4	; MOVSB; ADD SI,3 as the long below the pair (guest bytes descending)
VC_RET		equ	$0bcd		; the last call's return IP (+014CD)
VC_FRAME	equ	44		; d0-d5/a1-a5 saved

rt_hle_view_copy:
	tst.b	G_TF(a6)
	bne	vc_no
	tst.b	G_DF(a6)
	bne	vc_no
	cmp.w	#$a000,G_ES(a6)
	bne	vc_no
	move.w	G_DS(a6),d7
	sub.w	#$9001,d7
	cmp.w	#$1fff,d7
	bcs	vc_no			; DS's 64 KiB meet the window
	cmp.w	#$3c5,d2
	bne	vc_no
	tst.b	rt_vga_fast
	beq	vc_no
	tst.l	rt_vga_planes
	beq	vc_no
	cmp.b	#2,rt_vga_regs		; seq_index, the struct's first byte (vga.c)
	bne	vc_no
	move.w	d4,d7
	eori.w	#$7fff,d7
	cmp.w	#1,d7
	beq	vc_no			; SP 1
	movem.l	d0-d5/a1-a5,-(sp)
	lsl.l	#4,d6
	movea.l	a6,a0
	suba.l	d6,a0			; CS's byte IP at a0 - IP
	lea	(-VC_CELLS-3,a0),a0	; the first pair's long
	moveq	#0,d0			; n
.scan:	cmp.l	#VC_PAIR,(a0)
	bne.s	.ret
	subq.l	#4,a0
	addq.w	#1,d0
	cmp.w	#VC_PAIRS,d0
	bne.s	.scan
.ret:	cmp.b	#$c3,(3,a0)
	bne	vc_out
	move.w	d5,d2
	eori.w	#$7fff,d2		; BP
	cmp.w	#$7b50,d2
	bhi	vc_out
	move.w	($7ffe-VC_LIMIT,a2),d6	; the limit
	cmp.w	#-1,d6
	blt	vc_out
	moveq	#1,d1			; the rows: 1, or BP - limit
	cmp.w	d6,d2
	ble.s	.rows
	move.w	d2,d1
	sub.w	d6,d1
.rows:	tst.w	d0
	beq.s	.copy			; no pair: no store
	move.w	d2,d4			; BP of the row
	move.w	d1,d5			; rows left
.check:	moveq	#0,d7
	move.w	d3,d7
	add.l	d0,d7
	cmp.l	#$10000,d7
	bhi	vc_out			; DI's run
	bsr	vc_cx
	move.l	d0,d7
	lsl.l	#2,d7
	add.l	d6,d7
	cmp.l	#$10000,d7
	bhi	vc_out			; SI's run
	add.w	#80,d3
	subq.w	#1,d4
	subq.w	#1,d5
	bne.s	.check
.copy:	move.w	(12+2,sp),d3		; BX
	move.w	d2,d4
	move.w	d1,d5
	movea.l	rt_vga_planes,a1
	lea	rt_vga_blocks,a4
.row:	bsr	vc_cx			; d6 CX
	tst.w	d0
	beq.s	.next
	lea	($7fff,a3),a0
	addq.l	#1,a0
	suba.l	d6,a0			; past DS:CX, for the predecrement
	moveq	#0,d7
	move.w	d3,d7
	lsl.l	#2,d7
	lea	(a1,d7.l),a5		; plane 0 of offset BX
	move.w	d0,d1
	subq.w	#1,d1
.long:	move.l	-(a0),d7		; DS:[CX + 3] .. DS:[CX]
	ror.w	#8,d7
	swap	d7
	ror.w	#8,d7
	move.l	d7,(a5)+		; planes 0-3 of the offset
	dbra	d1,.long
	moveq	#0,d7			; the groups of BX .. BX + n - 1
	move.w	d3,d7
	move.l	d7,d1
	add.l	d0,d1
	subq.l	#1,d1
	lsr.l	#3,d1
	lsr.l	#3,d7
	sub.w	d7,d1
.mark:	st	(a4,d7.l)
	addq.l	#1,d7
	dbra	d1,.mark
.next:	add.w	#80,d3
	subq.w	#1,d4
	subq.w	#1,d5
	bne.s	.row
	tst.w	d0
	beq.s	.regs
	st	rt_vga_dirty
.regs:	move.w	d6,d1			; CX
	move.w	d0,d7
	lsl.w	#2,d7
	add.w	d6,d7
	movea.w	d7,a4			; SI = CX + 4n
	move.w	d3,d7
	sub.w	#80,d7
	add.w	d0,d7
	movea.w	d7,a5			; DI = the last BX + n
	move.w	($7ffe-VC_LIMIT,a2),d7	; CMP BP,limit
	move.w	d4,d6
	move.b	d6,G_AF(a6)
	eor.b	d7,G_AF(a6)
	sub.w	d7,d6
	move.w	ccr,G_FL(a6)
	move.b	d6,G_PF(a6)
	eor.b	d6,G_AF(a6)
	move.w	d4,d5
	eori.w	#$7fff,d5		; BP
	move.l	(sp),d0
	move.b	#1,d0			; AL
	move.l	(8,sp),d2		; DX
	move.l	(16,sp),d4		; SP
	movea.l	(24,sp),a1		; ES's base
	lea	(VC_FRAME,sp),sp
	move.w	d4,d7
	addq.w	#2,d7
	move.w	#VC_RET,(-1,a2,d7.w)	; SS:[SP - 2], as the call stores it
	move.l	#$3c5,d7
	moveq	#1,d6
	jsr	rt_out8			; the map mask 1
	moveq	#1,d7
	rts
vc_out:	movem.l	(sp)+,d0-d5/a1-a5
vc_no:	moveq	#0,d7
	rts

; d6.l = SS:[2 d4 + 95Eh] zero-extended (d4 the row's BP, at most 7B50h)
vc_cx:	moveq	#0,d6
	move.w	d4,d6
	add.w	d6,d6
	add.w	#VC_TABLE+1,d6		; the word's second byte
	eori.w	#$7fff,d6
	move.w	(a2,d6.w),d6
	swap	d6
	clr.w	d6
	swap	d6
	rts
