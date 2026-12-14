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
; Native form (AGENTS.md, the native-code rule): the four edges are 32-bit accumulators
; held in d4 and a1-a3 (hi:lo, each step one ADD.L; the pass saves the two it needs), the
; constants they displace (SP and the ES, SS and DS bases) in the frame; their steps, Y, the
; two vertex ys and the mask read once; the span's steps kept in the frame. A scanline's
; checks and its commit share SI, DI and CX; its pointers come from the bases + 8000h. Y, the edges and the span's patched
; operands (once a scanline computed them) go back to guest memory once, at the endpoint
; or the head's resume: nothing observes a row's intermediate state
; (docs/native-compute.md). What the spans read is kept apart from that stale state: the
; table's 64 KiB from the variables and the operands (declined at entry), and, where SS's
; 64 KiB meets them, each scanline's source row from both (a scanline not handled). The row
; table is read live each scanline. Offsets wrap at 16 bits as the generated code's. No
; flag is live at any resume.
; Resumes (d7): 1 +0118C, 2 +011D1 (the endpoints ascending), 3 +010DA (the first of the
; root loop heads) at the start of a scanline it does not handle after one it did; the
; hook there declines that scanline, and the generated code runs it (a divide error
; included).
; Declined (d7 = 0) before any write: TF or DF set; DS not SS:[7D4h]; ES (the view
; buffer) or the table's segment in the VGA window, or below the cell caches' segment
; limit (the generated load's check); ES in the EMS frame (D001h or above); ES's 64 KiB
; meeting the variables, the patched operands or SS:[7D4h]; the table's 64 KiB meeting
; the variables or the operands; and at its first scanline what it does not handle: a
; divide error (a difference of 8000h over CX FFFFh), a span past ES's or SS's 64 KiB end,
; or a source row meeting the variables or the operands. With the table at D001h or
; above, rt_ems_seg_read runs once for it, as the generated load's check does, before its
; first byte is read.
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
EXIT_R	equ	1			; +0118C
EXIT_L	equ	2			; +011D1
HEAD_ID	equ	3			; +010DA

F_CS	equ	0			; CS's byte IP at F_CS - IP
F_TAB	equ	4			; the table's base - 8000h (an unsigned .l index of NOT BX + AL)
F_TSEG	equ	8
F_EMS	equ	10			; rt_ems_seg_read run, or the table below the frame
F_OPS	equ	11			; a scanline computed the span's steps
F_S	equ	12			; the four edges' steps, hi:lo longs (E_V .. E_XR)
F_Y	equ	28
F_Y0	equ	30			; Y at entry: a scanline stored once Y differs
F_LEFT	equ	32			; CS:087Fh, CS:0885h
F_RIGHT	equ	34
F_DXS	equ	36			; the span's steps: CS:083Ch, CS:0838h
F_BPS	equ	38
F_MASK	equ	40			; CS:0830h
F_SRC	equ	42			; SS's 64 KiB meet the variables or the operands
F_SSL	equ	44			; SS's linear first
F_VLO	equ	48			; the variables' linear first and last, the operands'
F_VHI	equ	52
F_OLO	equ	56
F_OHI	equ	60
F_ES8	equ	64			; ES's base + 8000h: ES:DI + 1 is F_ES8 - DI
F_SS8	equ	68			; SS's likewise
F_K	equ	72			; d4 (SP), a1-a3 (the ES, SS and DS bases) at entry
F_DSB	equ	84			; DS's base (F_K's last)
F_SIZE	equ	88

; the edges' steps in the frame, and the edges: [hi]:[lo] += CS:hi_ip:lo_ip
E_V	equ	0			; d4: [7BDh]:[7C1h] += CS:0853h:084Dh
E_XL	equ	4			; a1: [7B7h]:[7B9h] += CS:085Fh:0859h
E_VR	equ	8			; a2: [7C9h]:[7CDh] += CS:086Bh:0865h
E_XR	equ	12			; a3: [7C3h]:[7C5h] += CS:0877h:0871h

; an edge into d7 and its step into the frame: k, hi, lo, hi_ip, lo_ip (a0 CS's base, a3 DS's)
	macro	EDGE_IN
	move.w	(-\4-1,a0),d7
	swap	d7
	move.w	(-\5-1,a0),d7
	move.l	d7,(F_S+\1,sp)
	move.w	($7ffe-\2,a3),d7
	swap	d7
	move.w	($7ffe-\3,a3),d7
	endm

; an edge back to its variables: reg, hi, lo (a0 DS's base; d6 scratch)
	macro	EDGE_OUT
	move.l	\1,d6
	move.w	d6,($7ffe-\3,a0)
	swap	d6
	move.w	d6,($7ffe-\2,a0)
	endm

; C set if the linear range d6.l..d7.l meets the frame's range \1 (its first and last)
	macro	MEETS
	cmp.l	(\1,sp),d7
	bcs.s	.\@
	cmp.l	(\1+4,sp),d6
	bhi.s	.\@
	bra	tl_out
.\@:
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
	bcs	.no
	cmp.w	#$d001,d7
	bcc	.no			; ES in the EMS frame
	move.w	($7ffe-TABSEG,a3),d7
	bsr	tl_seg
	bcs	.no
	; ES's 64 KiB apart from the variables, the patched operands and SS:[7D4h]
	movea.w	G_ES(a6),a0
	move.w	G_DS(a6),d7
	move.l	#VARS_LO,d4
	move.l	#VARS_HI,d5
	bsr	tl_apart
	bcs	.no
	move.l	(sp),d7			; CS
	move.l	#OPS_LO,d4
	move.l	#OPS_HI,d5
	bsr	tl_apart
	bcs	.no
	move.w	G_SS(a6),d7
	move.l	#DSWORD,d4
	move.l	#DSWORD+1,d5
	bsr	tl_apart
	bcs	.no
	; the table's apart from the variables and the operands (stale while the loop runs)
	movea.w	($7ffe-TABSEG,a3),a0
	move.w	G_DS(a6),d7
	move.l	#VARS_LO,d4
	move.l	#VARS_HI,d5
	bsr	tl_apart
	bcs	.no
	move.l	(sp),d7			; CS
	move.l	#OPS_LO,d4
	move.l	#OPS_HI,d5
	bsr	tl_apart
	bcs	.no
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
	movem.l	d4/a1-a3,(F_K,sp)	; SP and the bases: the edges take their registers
	move.l	a0,(F_CS,sp)
	sf	(F_OPS,sp)
	move.l	a1,d7
	add.l	#$8000,d7
	move.l	d7,(F_ES8,sp)
	move.l	a2,d7
	add.l	#$8000,d7
	move.l	d7,(F_SS8,sp)
	move.w	($7ffe-TABSEG,a3),d7
	move.w	d7,(F_TSEG,sp)
	cmp.w	#$d001,d7
	scs	(F_EMS,sp)		; below the frame: nothing to expose
	moveq	#0,d6
	move.w	d7,d6
	lsl.l	#4,d6
	neg.l	d6
	add.l	a6,d6
	sub.l	#$7fff+$8000,d6
	move.l	d6,(F_TAB,sp)		; lower.putseg's base - 8000h
	move.w	($7ffe-Y,a3),d7
	move.w	d7,(F_Y,sp)
	move.w	d7,(F_Y0,sp)
	move.w	(-LEFT_IP-1,a0),(F_LEFT,sp)
	move.w	(-RIGHT_IP-1,a0),(F_RIGHT,sp)
	move.w	(-MASK_IP-1,a0),(F_MASK,sp)
	move.w	(-DX_IP-1,a0),(F_DXS,sp)
	move.w	(-BP_IP-1,a0),(F_BPS,sp)
	; the stale state's linear ranges, and whether SS's 64 KiB meet them
	moveq	#0,d6
	move.w	G_DS(a6),d6
	lsl.l	#4,d6
	move.l	d6,d7
	add.l	#VARS_LO,d6
	add.l	#VARS_HI,d7
	movem.l	d6-d7,(F_VLO,sp)
	move.l	a6,d6
	sub.l	a0,d6			; CS's linear first
	move.l	d6,d7
	add.l	#OPS_LO,d6
	add.l	#OPS_HI,d7
	movem.l	d6-d7,(F_OLO,sp)
	moveq	#0,d6
	move.w	G_SS(a6),d6
	lsl.l	#4,d6
	move.l	d6,(F_SSL,sp)
	move.l	d6,d7
	add.l	#$ffff,d7		; SS's 64 KiB
	movem.l	d0-d1,-(sp)
	moveq	#0,d1
	movem.l	(F_VLO+8,sp),d0/a0
	cmp.l	a0,d6
	bhi.s	.v
	cmp.l	d0,d7
	bcs.s	.v
	moveq	#1,d1			; SS meets the variables
.v:	movem.l	(F_OLO+8,sp),d0/a0
	cmp.l	a0,d6
	bhi.s	.o
	cmp.l	d0,d7
	bcs.s	.o
	moveq	#1,d1			; SS meets the operands
.o:	move.b	d1,(F_SRC+8,sp)
	movem.l	(sp)+,d0-d1
	movea.l	(F_CS,sp),a0
	EDGE_IN	E_V,$07bd,$07c1,$0853,$084d
	move.l	d7,d4
	EDGE_IN	E_XL,$07b7,$07b9,$085f,$0859
	movea.l	d7,a1
	EDGE_IN	E_VR,$07c9,$07cd,$086b,$0865
	movea.l	d7,a2
	EDGE_IN	E_XR,$07c3,$07c5,$0877,$0871
	movea.l	d7,a3

; ---- a scanline: checked first, no guest state changed (d6, d7, a0) ----
tl_line:
	move.w	(F_Y,sp),d6
	add.w	d6,d6
	move.w	#$7ffe-ROWS,d7
	sub.w	d6,d7			; 7FFEh - (2 Y + 95Eh), at 16 bits
	movea.l	(F_DSB,sp),a0
	move.w	(a0,d7.w),d7		; the row's offset
	move.l	a1,d6
	swap	d6			; SI = [7B7h]
	add.w	d6,d7
	movea.w	d7,a0			; DI, for the scanline (a5 the guest's until it is taken)
	move.l	a3,d7
	swap	d7
	sub.w	d6,d7			; CX = [7C3h] - SI
	bmi	tl_nospan		; CX + 1 at most 0: no span
	add.w	#SRC,d6
	add.w	d7,d6			; the source row's last, SI + 7F2h + CX
	bcs	tl_out			; the source past SS's end
	tst.b	(F_SRC,sp)
	bne	tl_srcchk
tl_es:	move.w	a0,d6
	add.w	d7,d6			; the span's last, DI + CX
	bcs	tl_out			; the span past ES's end

; ---- the scanline, the original's (d7 CX, a0 DI) ----
tl_go1:	movea.l	a0,a5			; DI = the row's offset + SI
	move.l	a1,d6
	swap	d6
	movea.w	d6,a4			; SI = [7B7h]
	move.w	d7,d1			; CX
	beq.s	.skip
	move.l	d4,d6
	swap	d6			; BP = [7BDh]
	move.w	d6,d5
	eori.w	#$7fff,d5
	move.l	a2,d7
	swap	d7
	sub.w	d6,d7			; [7C9h] - BP
	ext.l	d7
	divs.w	d1,d7
	move.w	d7,d6			; the quotient, CS:083Ch's
	swap	d7			; the remainder
	ext.l	d7
	asl.l	#8,d7
	asl.l	#7,d7			; r shl 15 (SAR DX,1; RCR AX,1)
	divs.w	d1,d7
	ext.l	d7			; CWD
	add.l	d7,d7			; SHL AX,1; RCL DX,1
	move.w	d7,d0			; AX
	move.w	d7,(F_BPS,sp)		; CS:0838h, BP's step
	swap	d7
	move.w	d7,d2			; DX
	add.w	d7,d6			; CS:083Ch + DX
	move.w	d6,(F_DXS,sp)		; CS:083Ch, DX's step
	st	(F_OPS,sp)
.skip:	addq.w	#1,d1			; INC CX
	ble	tl_edges		; no span (+011E0's JMP +01145)
	move.w	d5,d2
	eori.w	#$7fff,d2		; DX = BP
	move.w	d4,d5			; BP = [7C1h] (the pass's own form)
	tst.b	(F_EMS,sp)
	beq	tl_ems
tl_pass0:
	movem.l	d4/a1,-(sp)		; the V and left edges: the pass takes their registers
	movea.l	(F_TAB+8,sp),a1		; DS the table (- 8000h)
	move.w	(F_MASK+8,sp),d4	; the mask
	move.w	(F_DXS+8,sp),d6		; DX's step
	movea.w	(F_BPS+8,sp),a0		; BP's step
	moveq	#0,d7
	move.w	a4,d7
	add.w	#SRC,d7			; SI + 7F2h
	movea.l	(F_SS8+8,sp),a4
	suba.l	d7,a4			; SS:SI + 1 for the predecrement
	moveq	#0,d7
	move.w	a5,d7			; DI
	movea.l	(F_ES8+8,sp),a5
	suba.l	d7,a5			; ES:DI + 1
	subq.w	#1,d1			; the passes - 1 (DBF)
.pass:	move.w	d2,d3
	and.w	d4,d3			; BX = DX and mask
	moveq	#0,d7
	move.b	-(a4),d7		; LODSB SS:
	add.w	d3,d7			; BX + AL
	not.w	d7			; FFFFh - that: the table's byte at a1 + it
	move.b	(a1,d7.l),-(a5)		; XLAT, STOSB
	add.w	a0,d5			; BP += step: X the carry
	addx.w	d6,d2			; DX += step + carry
	dbf	d1,.pass
	move.b	(a5),d0			; AL the last byte stored
	clr.w	d1			; CX 0
	eori.w	#$7fff,d5
	move.l	(F_SS8+8,sp),d7
	sub.l	a4,d7
	movea.w	d7,a4			; SI + 7F2h + count
	move.l	(F_ES8+8,sp),d7
	sub.l	a5,d7
	movea.w	d7,a5			; DI + count
	movem.l	(sp)+,d4/a1
tl_edges:
	add.l	(F_S+E_V,sp),d4		; the four edges: ADD lo, ADC hi
	adda.l	(F_S+E_XL,sp),a1
	adda.l	(F_S+E_VR,sp),a2
	adda.l	(F_S+E_XR,sp),a3
	move.w	(F_Y,sp),d1
	subq.w	#1,d1			; DEC [7CFh]
	move.w	d1,(F_Y,sp)		; CX
	cmp.w	(F_LEFT,sp),d1
	ble.s	.left
	cmp.w	(F_RIGHT,sp),d1
	ifd	UW_SYNC
	bgt	tl_out			; the head, to poll
	else
	bgt	tl_line
	endif
	moveq	#EXIT_R,d7
	bra.s	tl_ret
.left:	moveq	#EXIT_L,d7

; the frame back to guest memory: Y, the edges, the span's operands once computed; SP and
; the bases back (d7 kept)
tl_ret:	movea.l	(F_DSB,sp),a0
	move.w	(F_Y,sp),($7ffe-Y,a0)
	EDGE_OUT	d4,$07bd,$07c1
	EDGE_OUT	a1,$07b7,$07b9
	EDGE_OUT	a2,$07c9,$07cd
	EDGE_OUT	a3,$07c3,$07c5
	tst.b	(F_OPS,sp)
	beq.s	.done
	movea.l	(F_CS,sp),a0
	move.w	(F_DXS,sp),(-DX_IP-1,a0)	; CS:083Ch
	move.w	(F_BPS,sp),(-BP_IP-1,a0)	; CS:0838h
.done:	movem.l	(F_K,sp),d4/a1-a3
	lea	(F_SIZE,sp),sp
	rts

; a scanline not handled: declined at the first, else the loop head
tl_out:	move.w	(F_Y,sp),d7
	cmp.w	(F_Y0,sp),d7
	beq.s	.none
	moveq	#HEAD_ID,d7
	bra.s	tl_ret
.none:	movem.l	(F_K,sp),d4/a1-a3
	lea	(F_SIZE,sp),sp
tl_no:	moveq	#0,d7
	rts

; no span (d7 CX, negative): CX FFFFh divides the edge's difference by it
tl_nospan:
	cmp.w	#$ffff,d7
	bne	tl_go1
	move.l	a2,d6
	swap	d6
	move.l	d4,d7
	swap	d7
	sub.w	d7,d6
	cmp.w	#$8000,d6
	beq	tl_out			; IDIV of 8000h by FFFFh
	moveq	#-1,d7			; CX
	bra	tl_go1

; the source row (d6 its last offset, d7 CX) against the stale state, SS meeting it
tl_srcchk:
	and.l	#$ffff,d6
	add.l	(F_SSL,sp),d6		; the source row's linear last
	and.l	#$ffff,d7
	neg.l	d7
	add.l	d6,d7			; and first
	exg	d6,d7
	MEETS	F_VLO			; the source over the variables
	MEETS	F_OLO			; the source over the operands
	move.l	a3,d7
	swap	d7
	move.l	a1,d6
	swap	d6
	sub.w	d6,d7			; CX again
	bra	tl_es

; the table in the EMS frame, its first span: its frame pages, as its load copies them in
tl_ems:	st	(F_EMS,sp)
	move.w	G_DS(a6),-(sp)
	move.w	(F_TSEG+2,sp),G_DS(a6)
	jsr	rt_ems_seg_read		; the table's frame pages, as its load copies them in (read only)
	move.w	(sp)+,G_DS(a6)
	bra	tl_pass0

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

; C set if the 64 KiB of segment a0.w meet segment d7.w's bytes d4.l..d5.l (inclusive);
; d4, d5 kept
tl_apart:
	movem.l	d4-d5,-(sp)
	moveq	#0,d6
	move.w	d7,d6
	lsl.l	#4,d6
	add.l	d6,d4			; the bytes' linear first and last
	add.l	d6,d5
	moveq	#0,d6
	move.w	a0,d6
	lsl.l	#4,d6			; the window's first
	cmp.l	d6,d5
	bcs.s	.ok			; they end below it
	add.l	#$ffff,d6
	cmp.l	d6,d4
	bhi.s	.ok			; they start above its last
	movem.l	(sp)+,d4-d5
	ori.b	#1,ccr
	rts
.ok:	movem.l	(sp)+,d4-d5
	andi.b	#$fe,ccr
	rts
