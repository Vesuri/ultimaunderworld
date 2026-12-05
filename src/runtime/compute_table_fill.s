; Native compute row (annotations/hle.csv kind compute, resume continue with exits; the
; contract of docs/native-compute.md, tools/compute_oracle.py), on the generated
; state-block equates; the form of compute_tex_fill.s. Owner decision 2026-12-02
; (docs/design.md, "S13 speed items"): the span fillers as whole-routine natives.
;
; rt_hle_table_fill: UW.EXE+010DA..+01189, the table filler's scanline loop (the filler
; at +00FDA), to its two edge setups as endpoints, +0118C (MOV BX,[7B5h] before CALL
; +0D3A, the right edge's next vertex) and +011D1 (MOV BX,[7B3h] before CALL +0DD1, the
; left edge's); the range to +011E3 (the JMP +01145 at +011E0). A scanline (the
; variables DS:07A9h-07D4h; DS is SS:[7D4h] outside the span):
;   DI = [2 [7CFh] + 95Eh] + [7B7h] (ES the view buffer), SI = [7B7h], CX = [7C3h] - SI;
;   with CX not 0, BP = [7BDh] and the steps (patched operands,
;   annotations/self-modifying.csv): CS:083Ch = ([7C9h] - BP) / CX (IDIV), its remainder
;   r, CS:0838h and the carry into CS:083Ch from (r shl 15) / CX shl 1; CX + 1, at most 0
;   no span (+011E0: to +01145); else DX = BP, SI + 7F2h, BP = [7C1h], DS = [7AFh] (the
;   table), the span (+0112C: CX passes of BX = DX and CS:0830h, AL = SS:[SI] (LODSB SS:),
;   XLAT, STOSB, BP and DX (with BP's carry) stepped), DS back; [7CFh] - 1 (the next row
;   up); the four edge sums (ADD, then ADC with its carry) by the operands at
;   CS:084Dh-0877h; CX = [7CFh]; at most CS:087Fh (signed) the left endpoint, at most
;   CS:0885h the right, else the next scanline.
; Each scanline's reads and writes come in the original's order through guest memory;
; offsets wrap at 16 bits as the generated code's. No flag is live at any resume.
; Resumes (d7): 1 +0118C, 2 +011D1 (the endpoints ascending), 3 +010DA (the first of the
; root loop heads) at the start of a scanline it does not handle after one it did; the
; hook there declines that scanline, and the generated code runs it (a divide error
; included).
; Declined (d7 = 0) before any write: TF or DF set; DS not SS:[7D4h]; ES (the view
; buffer) or the table's segment in the VGA window, or below the cell caches' segment
; limit (the generated load's check); ES in the EMS frame (D001h or above); ES's 64 KiB
; meeting the variables, the patched operands or SS:[7D4h]; and at its first scanline
; what it does not handle: a divide error (a difference of 8000h over CX FFFFh) or a span
; past ES's or SS's 64 KiB end. With the table at D001h or above, rt_ems_seg_read runs once
; for it, as the generated load's check does, before its first byte is read.
;
; In the sync image (UW_SYNC) one scanline a call, then the loop head's resume: the row keeps
; its head in the sync set (annotations/hle.csv sync head; owner, 2026-12-03), where the
; generated code polls and enters it again. Production runs the loop whole.
;
; ABI (docs/native-compute.md): d0-d3 AX CX DX BX, d4/d5 SP/BP xor 7FFFh,
; a4/a5 SI/DI, a1/a2/a3 ES/SS/DS bases, a6 TOP (guest byte L at TOP - L);
; d6.l = CS at entry; d6, d7, a0 scratch.

	include	"equates.i"

	xdef	rt_hle_table_fill
	xref	rt_ems_seg_read,smc_seg_limit

	section	.text,code

MASK_IP	equ	$0830			; the span's AND BX,mask
BP_IP	equ	$0838			; ADD BP,step
DX_IP	equ	$083c			; ADC DX,step
LEFT_IP	equ	$087f			; CMP CX,y: the left edge's next vertex
RIGHT_IP	equ	$0885		; CMP CX,y: the right edge's
OPS_LO	equ	$0830			; the patched operands' first byte and the last
OPS_HI	equ	$0886
VARS_LO	equ	$07a9			; the filler's variables
VARS_HI	equ	$07d5
TABSEG	equ	$07af			; the table's segment
DSWORD	equ	$07d4			; SS: DS
ROWS	equ	$095e
SRC	equ	$07f2			; SS: the source row, at SI + 7F2h
Y	equ	$07cf
XL	equ	$07b7			; the left x, the right x
XR	equ	$07c3
EXIT_R	equ	1			; +0118C
EXIT_L	equ	2			; +011D1
HEAD_ID	equ	3			; +010DA

F_CS	equ	0			; CS's byte IP at F_CS - IP
F_TAB	equ	4			; the table's base
F_TSEG	equ	8
F_DONE	equ	10			; a scanline stored
F_EMS	equ	11			; rt_ems_seg_read run
F_SIZE	equ	12

; the four edge sums: [lo] += CS:lo_ip; [hi] += CS:hi_ip + carry (a0 CS's base)
	macro	EDGE
	move.w	(-\2-1,a0),d6
	add.w	d6,($7ffe-\1,a3)
	move.w	(-\4-1,a0),d6
	move.w	($7ffe-\3,a3),d7
	addx.w	d6,d7
	move.w	d7,($7ffe-\3,a3)
	endm

rt_hle_table_fill:
	tst.b	G_TF(a6)
	bne	tl_no
	tst.b	G_DF(a6)
	bne	tl_no
	move.w	G_DS(a6),d7
	cmp.w	($7ffe-DSWORD,a2),d7
	bne	tl_no			; DS not SS:[7D4h]
	movem.l	d4-d5,-(sp)		; SP, BP
	move.l	d6,-(sp)		; CS
	move.w	G_ES(a6),d7
	bsr	tl_seg
	bcs.s	.no
	cmp.w	#$d001,d7
	bcc.s	.no			; ES in the EMS frame
	move.w	($7ffe-TABSEG,a3),d7
	bsr	tl_seg
	bcs.s	.no
	; ES's 64 KiB apart from the variables, the patched operands and SS:[7D4h]
	move.w	G_DS(a6),d7
	move.l	#VARS_LO,d4
	move.l	#VARS_HI,d5
	bsr	tl_apart
	bcs.s	.no
	move.l	(sp),d7			; CS
	move.l	#OPS_LO,d4
	move.l	#OPS_HI,d5
	bsr	tl_apart
	bcs.s	.no
	move.w	G_SS(a6),d7
	move.l	#DSWORD,d4
	move.l	#DSWORD+1,d5
	bsr	tl_apart
	bcs.s	.no
	move.l	(sp)+,d6
	movem.l	(sp)+,d4-d5
	lsl.l	#4,d6
	movea.l	a6,a0
	suba.l	d6,a0			; CS's byte IP at a0 - IP
	bra.s	tl_go
.no:	addq.l	#4,sp
	movem.l	(sp)+,d4-d5
	bra	tl_no

tl_go:
	lea	(-F_SIZE,sp),sp
	move.l	a0,(F_CS,sp)
	clr.w	(F_DONE,sp)		; F_DONE, F_EMS
	move.w	($7ffe-TABSEG,a3),d7
	move.w	d7,(F_TSEG,sp)
	moveq	#0,d6
	move.w	d7,d6
	lsl.l	#4,d6
	neg.l	d6
	add.l	a6,d6
	sub.l	#$7fff,d6
	move.l	d6,(F_TAB,sp)		; lower.putseg's base

; ---- a scanline: checked first, no guest state changed ----
tl_line:
	move.w	($7ffe-XL,a3),d6	; SI
	move.w	($7ffe-XR,a3),d7
	sub.w	d6,d7			; CX
	beq.s	.nodiv
	cmp.w	#$ffff,d7
	bne.s	.nodiv
	move.w	($7ffe-$07c9,a3),d6
	sub.w	($7ffe-$07bd,a3),d6
	cmp.w	#$8000,d6
	beq	tl_out			; IDIV of 8000h by FFFFh
	bra.s	tl_go1			; CX + 1 is 0: no span
.nodiv:	addq.w	#1,d7
	ble.s	tl_go1			; no span
	and.l	#$ffff,d7		; the count
	move.w	($7ffe-Y,a3),d6
	add.w	d6,d6
	add.w	#ROWS,d6
	neg.w	d6
	add.w	#$7ffe,d6
	move.w	(a3,d6.w),d6		; the row's offset
	add.w	($7ffe-XL,a3),d6	; DI (16 bits)
	and.l	#$ffff,d6
	add.l	d7,d6
	cmp.l	#$10000,d6
	bhi	tl_out			; the span past ES's end
	move.w	($7ffe-XL,a3),d6
	add.w	#SRC,d6			; SI + 7F2h (16 bits)
	and.l	#$ffff,d6
	add.l	d7,d6
	cmp.l	#$10000,d6
	bhi	tl_out			; the source past SS's end

; ---- the scanline, the original's ----
tl_go1:	st	(F_DONE,sp)
	move.w	($7ffe-Y,a3),d7
	add.w	d7,d7
	add.w	#ROWS,d7
	neg.w	d7
	add.w	#$7ffe,d7
	move.w	(a3,d7.w),d7		; DI = the row's offset
	move.w	($7ffe-XL,a3),d6
	movea.w	d6,a4			; SI = [7B7h]
	add.w	d6,d7
	movea.w	d7,a5			; DI + SI
	move.w	($7ffe-XR,a3),d1
	sub.w	d6,d1			; CX
	beq	.skip
	movea.l	(F_CS,sp),a0
	move.w	($7ffe-$07bd,a3),d6	; BP = [7BDh]
	move.w	d6,d5
	eori.w	#$7fff,d5
	move.w	($7ffe-$07c9,a3),d7
	sub.w	d6,d7
	ext.l	d7
	divs.w	d1,d7
	move.w	d7,(-DX_IP-1,a0)	; CS:083Ch, DX's step
	swap	d7			; the remainder
	ext.l	d7
	moveq	#15,d6
	asl.l	d6,d7			; r shl 15 (SAR DX,1; RCR AX,1)
	divs.w	d1,d7
	ext.l	d7			; CWD
	add.l	d7,d7			; SHL AX,1; RCL DX,1
	move.w	d7,d0			; AX
	move.w	d7,(-BP_IP-1,a0)	; CS:0838h, BP's step
	swap	d7
	move.w	d7,d2			; DX
	add.w	d7,(-DX_IP-1,a0)	; CS:083Ch + DX
.skip:	addq.w	#1,d1			; INC CX
	ble	tl_edges		; no span (+011E0's JMP +01145)
	move.w	d5,d2
	eori.w	#$7fff,d2		; DX = BP
	move.w	a4,d7
	add.w	#SRC,d7
	movea.w	d7,a4			; SI + 7F2h
	move.w	($7ffe-$07c1,a3),d5
	eori.w	#$7fff,d5		; BP = [7C1h]
	tst.b	(F_EMS,sp)
	bne.s	.ems
	cmp.w	#$d001,(F_TSEG,sp)
	bcs.s	.ems
	st	(F_EMS,sp)
	move.w	G_DS(a6),-(sp)
	move.w	(F_TSEG+2,sp),G_DS(a6)
	jsr	rt_ems_seg_read		; the table's frame pages, as its load copies them in (read only)
	move.w	(sp)+,G_DS(a6)
.ems:	movea.l	(F_CS,sp),a0
	movem.l	d4/a1-a3,-(sp)
	move.w	a4,-(sp)		; SI at the span's start
	move.w	a5,-(sp)		; DI
	move.w	d1,-(sp)		; the count
	movea.l	(F_TAB+22,sp),a3	; DS the table
	move.w	(-MASK_IP-1,a0),d4	; the mask
	move.w	(-DX_IP-1,a0),d6	; DX's step
	move.w	(-BP_IP-1,a0),d7
	movea.w	d7,a0			; BP's step
	moveq	#0,d7
	move.w	(4,sp),d7		; SI
	lea	($7fff,a2),a4
	addq.l	#1,a4
	suba.l	d7,a4			; SS:SI + 1 for the predecrement
	move.w	(2,sp),d7		; DI
	lea	($7fff,a1),a5
	addq.l	#1,a5
	suba.l	d7,a5			; ES:DI + 1
	eori.w	#$7fff,d5		; BP
.pass:	move.w	d2,d3
	and.w	d4,d3			; BX = DX and mask
	moveq	#0,d7
	move.b	-(a4),d7		; LODSB SS:
	add.w	d3,d7			; BX + AL
	eori.w	#$7fff,d7
	move.b	(a3,d7.w),d0		; XLAT
	move.b	d0,-(a5)		; STOSB
	add.w	a0,d5			; BP += step: X the carry
	addx.w	d6,d2			; DX += step + carry
	subq.w	#1,d1
	bne.s	.pass
	eori.w	#$7fff,d5
	move.w	(sp)+,d6		; the count
	move.w	(sp)+,d7
	add.w	d6,d7
	movea.w	d7,a5			; DI + count
	move.w	(sp)+,d7
	add.w	d6,d7
	movea.w	d7,a4			; SI + count
	movem.l	(sp)+,d4/a1-a3		; DS back (SS:[7D4h])
tl_edges:
	movea.l	(F_CS,sp),a0
	subq.w	#1,($7ffe-Y,a3)		; DEC [7CFh]
	EDGE	$07c1,$084d,$07bd,$0853
	EDGE	$07b9,$0859,$07b7,$085f
	EDGE	$07cd,$0865,$07c9,$086b
	EDGE	$07c5,$0871,$07c3,$0877
	move.w	($7ffe-Y,a3),d1		; CX
	cmp.w	(-LEFT_IP-1,a0),d1
	ble.s	.left
	cmp.w	(-RIGHT_IP-1,a0),d1
	ifd	UW_SYNC
	bgt	tl_out			; the head, to poll
	else
	bgt	tl_line
	endif
	moveq	#EXIT_R,d7
	bra.s	tl_ret
.left:	moveq	#EXIT_L,d7
tl_ret:	lea	(F_SIZE,sp),sp
	rts

; a scanline not handled: declined at the first, else the loop head
tl_out:	tst.b	(F_DONE,sp)
	lea	(F_SIZE,sp),sp
	beq.s	tl_no
	moveq	#HEAD_ID,d7
	rts
tl_no:	moveq	#0,d7
	rts

; d7.w a segment: C set if it meets the VGA window (9001h-BFFFh) or is below the cell
; caches' limit; d4 scratch
tl_seg:	cmp.w	smc_seg_limit,d7
	bcs.s	.bad
	move.w	d7,d4
	sub.w	#$9001,d4
	cmp.w	#$2fff,d4
	bcs.s	.bad
	andi.b	#$fe,ccr
	rts
.bad:	ori.b	#1,ccr
	rts

; C set if ES's 64 KiB meet segment d7.w's bytes d4.l..d5.l (inclusive); d4, d5 kept
tl_apart:
	movem.l	d4-d5,-(sp)
	moveq	#0,d6
	move.w	d7,d6
	lsl.l	#4,d6
	add.l	d6,d4			; the bytes' linear first and last
	add.l	d6,d5
	moveq	#0,d6
	move.w	G_ES(a6),d6
	lsl.l	#4,d6			; ES's first
	cmp.l	d6,d5
	bcs.s	.ok			; they end below ES
	add.l	#$ffff,d6
	cmp.l	d6,d4
	bhi.s	.ok			; they start above ES's last
	movem.l	(sp)+,d4-d5
	ori.b	#1,ccr
	rts
.ok:	movem.l	(sp)+,d4-d5
	andi.b	#$fe,ccr
	rts
