; Native compute row (annotations/hle.csv kind compute, resume continue with exits; the
; contract of docs/native-compute.md, tools/compute_oracle.py), on the generated
; state-block equates; the form of compute_shade_pass.s. Owner decision 2026-12-02
; (docs/design.md, "S13 speed items"): the span fillers as whole-routine natives.
;
; rt_hle_tex_fill: UW.EXE+00B7E..+00C60, the textured polygon filler's scanline loop (the
; filler at +00ADA), to its end at +00C63 (CLI) and its two edge calls as exits, +00C5B
; (CALL +0960, the right edge's next vertex) and +00C9C (CALL +0A21, the left edge's);
; the edge setups stay generated. A scanline (the variables DS:07A9h-07D4h; DS is SS:[7D4h]
; throughout):
;   SI = [7B7h] (the left x), DI = [2 [7CFh] + 95Eh] + SI (the row's offset, ES the view
;   buffer), CX = [7C3h] - SI; with CX not 0, the steps of the span (patched operands,
;   annotations/self-modifying.csv): CS:02ECh = ([7C7h] - [7BBh]) / CX (IDIV), CS:02F3h =
;   ([7C9h] - [7BDh]) / CX, its remainder r, CS:02F0h and the carry into CS:02F3h from
;   (r shl 15) / CX shl 1; CX + 1, at most 0 the end (+00CA5); AX = [7BDh], DX = [7BBh],
;   BX 0, BP = [7C1h], DS = [7AFh] (the texture), the span (+00BDF: CX
;   passes of BL = DH, SI = (AX and CS:02E3h) + BX, MOVSB, DX, BP, AX stepped),
;   DS back; [7CFh] - 1 (the next row up); the six edge sums (ADD, then ADC with its
;   carry) by the operands at CS:0304h-0346h; CX = [7CFh]; at most CS:034Eh (signed) the
;   left exit, at most CS:0354h the right exit, else the next scanline.
; Each scanline's reads and writes come in the original's order through guest memory;
; offsets wrap at 16 bits as the generated code's. Every flag is live at the hook (the end's
; RETF, the edge calls): the exits and the head have CMP CX's, the end INC CX's with the
; CF of the ADD to CS:02F3h (or of the SUB that left CX 0).
; Resumes (d7): 1 +00C5B, 2 +00C63, 3 +00C9C (the endpoints ascending), 4 +00B7E (the
; first of the root loop heads) at the start of a scanline it does not handle after one
; it did; the hook there declines that scanline, and the generated code runs it (a divide
; error included).
; Declined (d7 = 0) before any write: TF or DF set; DS not SS:[7D4h]; ES (the view
; buffer) or the texture's segment in the VGA window, or below the cell caches' segment
; limit (the generated load's check); ES in the EMS frame (D001h or above); ES's 64 KiB meeting the variables, the patched
; operands or SS:[7D4h]; and at its first scanline what it does not handle: a divide
; error (a difference of 8000h over CX FFFFh) or a span past ES's 64 KiB end. With the
; texture at D001h or above, rt_ems_seg_read runs once for it, as the generated load's check
; does, before its first byte is read.
;
; In the sync image (UW_SYNC) one scanline a call, then the loop head's resume: the row keeps
; its head in the sync set (annotations/hle.csv sync head; owner, 2026-12-03), where the
; generated code polls and enters it again. Production runs the loop whole.
;
; ABI (docs/native-compute.md): d0-d3 AX CX DX BX, d4/d5 SP/BP xor 7FFFh,
; a4/a5 SI/DI, a1/a2/a3 ES/SS/DS bases, a6 TOP (guest byte L at TOP - L);
; d6.l = CS at entry; d6, d7, a0 scratch.

	include	"equates.i"

	xdef	rt_hle_tex_fill
	xref	rt_ems_seg_read,smc_seg_limit

	section	.text,code

MASK_IP	equ	$02e3			; the span's AND SI,mask
DX_IP	equ	$02ec			; its ADD DX,step
BP_IP	equ	$02f0			; ADD BP,step
AX_IP	equ	$02f3			; ADC AX,step
LEFT_IP	equ	$034e			; CMP CX,y: the left edge's next vertex
RIGHT_IP	equ	$0354		; CMP CX,y: the right edge's
OPS_LO	equ	$02e3			; the patched operands' first byte and the last
OPS_HI	equ	$0355
VARS_LO	equ	$07a9			; the filler's variables
VARS_HI	equ	$07d5
TEXSEG	equ	$07af			; the texture's segment
DSWORD	equ	$07d4			; SS: DS
ROWS	equ	$095e
Y	equ	$07cf
XL	equ	$07b7			; the left x, the right x
XR	equ	$07c3
EXIT_R	equ	1			; +00C5B
EXIT_END	equ	2		; +00C63
EXIT_L	equ	3			; +00C9C
HEAD_ID	equ	4			; +00B7E

F_CS	equ	0			; CS's byte IP at F_CS - IP
F_TEX	equ	4			; the texture's base
F_TSEG	equ	8
F_DONE	equ	10			; a scanline stored
F_EMS	equ	11			; rt_ems_seg_read run
F_SIZE	equ	12

; the six edge sums: [lo] += CS:lo_ip; [hi] += CS:hi_ip + carry (a0 CS's base)
	macro	EDGE
	move.w	(-\2-1,a0),d6
	add.w	d6,($7ffe-\1,a3)
	move.w	(-\4-1,a0),d6
	move.w	($7ffe-\3,a3),d7
	addx.w	d6,d7
	move.w	d7,($7ffe-\3,a3)
	endm

rt_hle_tex_fill:
	tst.b	G_TF(a6)
	bne	tf_no
	tst.b	G_DF(a6)
	bne	tf_no
	move.w	G_DS(a6),d7
	cmp.w	($7ffe-DSWORD,a2),d7
	bne	tf_no			; DS not SS:[7D4h]
	movem.l	d4-d5,-(sp)		; SP, BP
	move.l	d6,-(sp)		; CS
	move.w	G_ES(a6),d7
	bsr	tf_seg
	bcs.s	.no
	cmp.w	#$d001,d7
	bcc.s	.no			; ES in the EMS frame
	move.w	($7ffe-TEXSEG,a3),d7
	bsr	tf_seg
	bcs.s	.no
	; ES's 64 KiB apart from the variables, the patched operands and SS:[7D4h]
	move.w	G_DS(a6),d7
	move.l	#VARS_LO,d4
	move.l	#VARS_HI,d5
	bsr	tf_apart
	bcs.s	.no
	move.l	(sp),d7			; CS
	move.l	#OPS_LO,d4
	move.l	#OPS_HI,d5
	bsr	tf_apart
	bcs.s	.no
	move.w	G_SS(a6),d7
	move.l	#DSWORD,d4
	move.l	#DSWORD+1,d5
	bsr	tf_apart
	bcs.s	.no
	move.l	(sp)+,d6
	movem.l	(sp)+,d4-d5
	lsl.l	#4,d6
	movea.l	a6,a0
	suba.l	d6,a0			; CS's byte IP at a0 - IP
	bra.s	tf_go
.no:	addq.l	#4,sp
	movem.l	(sp)+,d4-d5
	bra	tf_no

tf_go:
	lea	(-F_SIZE,sp),sp
	move.l	a0,(F_CS,sp)
	clr.w	(F_DONE,sp)		; F_DONE, F_EMS
	move.w	($7ffe-TEXSEG,a3),d7
	move.w	d7,(F_TSEG,sp)
	moveq	#0,d6
	move.w	d7,d6
	lsl.l	#4,d6
	neg.l	d6
	add.l	a6,d6
	sub.l	#$7fff,d6
	move.l	d6,(F_TEX,sp)		; lower.putseg's base

; ---- a scanline: checked first, no guest state changed ----
tf_line:
	move.w	($7ffe-XL,a3),d6		; SI
	move.w	($7ffe-XR,a3),d7
	sub.w	d6,d7			; CX
	beq.s	.nodiv
	cmp.w	#$ffff,d7
	bne.s	.nodiv
	move.w	($7ffe-$07c7,a3),d6
	sub.w	($7ffe-$07bb,a3),d6
	cmp.w	#$8000,d6
	beq	tf_out			; IDIV of 8000h by FFFFh
	move.w	($7ffe-$07c9,a3),d6
	sub.w	($7ffe-$07bd,a3),d6
	cmp.w	#$8000,d6
	beq	tf_out
	bra.s	tf_go1			; CX + 1 is 0: the end, no span
.nodiv:	addq.w	#1,d7
	ble.s	tf_go1			; the end, no span
	move.w	($7ffe-Y,a3),d6
	add.w	d6,d6
	add.w	#ROWS,d6
	neg.w	d6
	add.w	#$7ffe,d6
	move.w	(a3,d6.w),d6		; the row's offset
	add.w	($7ffe-XL,a3),d6		; DI (16 bits)
	and.l	#$ffff,d6
	and.l	#$ffff,d7
	add.l	d7,d6
	cmp.l	#$10000,d6
	bhi	tf_out			; the span past ES's end

; ---- the scanline, the original's ----
tf_go1:	st	(F_DONE,sp)
	move.w	($7ffe-XL,a3),d6
	movea.w	d6,a4			; SI = [7B7h]
	move.w	($7ffe-Y,a3),d7
	add.w	d7,d7
	add.w	#ROWS,d7
	neg.w	d7
	add.w	#$7ffe,d7
	move.w	(a3,d7.w),d7
	add.w	d6,d7
	movea.w	d7,a5			; DI
	move.w	($7ffe-XR,a3),d1
	sub.w	d6,d1			; CX
	beq	.skip
	movea.l	(F_CS,sp),a0
	move.w	($7ffe-$07c7,a3),d7
	sub.w	($7ffe-$07bb,a3),d7
	ext.l	d7
	divs.w	d1,d7
	move.w	d7,(-DX_IP-1,a0)	; CS:02ECh, DX's step
	move.w	($7ffe-$07c9,a3),d7
	sub.w	($7ffe-$07bd,a3),d7
	ext.l	d7
	divs.w	d1,d7
	move.w	d7,(-AX_IP-1,a0)	; CS:02F3h, AX's step
	swap	d7			; the remainder
	ext.l	d7
	moveq	#15,d6
	asl.l	d6,d7			; r shl 15 (SAR DX,1; RCR AX,1)
	divs.w	d1,d7
	ext.l	d7			; CWD
	add.l	d7,d7			; SHL AX,1; RCL DX,1
	move.w	d7,d0			; AX
	move.w	d7,(-BP_IP-1,a0)	; CS:02F0h, BP's step
	swap	d7
	move.w	d7,d2			; DX
	add.w	d7,(-AX_IP-1,a0)	; CS:02F3h + DX
.skip:	moveq	#0,d7
	addx.w	d7,d7			; CF: X from the ADD to CS:02F3h, or the SUB to CX 0
	addq.w	#1,d1			; INC CX
	bgt.s	.span
	move.w	ccr,G_FL(a6)		; the end (+00CA5's JMP): INC's OF SF ZF, CF kept
	andi.w	#$000e,G_FL(a6)
	tst.b	d7
	beq.s	.nc
	ori.w	#$0011,G_FL(a6)		; CF (and X)
.nc:	move.b	d1,G_PF(a6)
	move.w	d1,d7
	subq.w	#1,d7
	eor.w	d1,d7
	eori.w	#1,d7
	move.b	d7,G_AF(a6)		; AF: CX ^ 1 ^ (CX + 1)
	lea	(F_SIZE,sp),sp
	moveq	#EXIT_END,d7
	rts
.span:	move.w	($7ffe-$07bd,a3),d0		; AX
	move.w	($7ffe-$07bb,a3),d2		; DX
	moveq	#0,d3			; BX
	move.w	($7ffe-$07c1,a3),d5
	eori.w	#$7fff,d5		; BP
	tst.b	(F_EMS,sp)
	bne.s	.ems
	cmp.w	#$d001,(F_TSEG,sp)
	bcs.s	.ems
	st	(F_EMS,sp)
	move.w	G_DS(a6),-(sp)
	move.w	(F_TSEG+2,sp),G_DS(a6)
	jsr	rt_ems_seg_read		; the texture's frame pages, as its load copies them in (read only)
	move.w	(sp)+,G_DS(a6)
.ems:	movea.l	(F_CS,sp),a0
	movem.l	d4/a2-a3,-(sp)
	move.w	a5,-(sp)		; DI at the span's start
	move.w	d1,-(sp)		; the count
	movea.l	(F_TEX+16,sp),a3	; DS the texture
	move.w	(-MASK_IP-1,a0),d4	; the mask
	move.w	(-AX_IP-1,a0),d6	; AX's step
	movea.w	(-BP_IP-1,a0),a2	; BP's step
	move.w	(-DX_IP-1,a0),d7
	movea.w	d7,a0			; DX's step
	lea	($7fff,a1),a5
	addq.l	#1,a5			; ES:DI + 1 for the predecrement
	moveq	#0,d7
	move.w	(2,sp),d7		; DI
	suba.l	d7,a5
	eori.w	#$7fff,d5		; BP
.pass:	move.w	d2,d7
	lsr.w	#8,d7
	move.b	d7,d3			; BL = DH
	move.w	d0,d7
	and.w	d4,d7
	add.w	d3,d7			; SI
	eori.w	#$7fff,d7		; 7FFFh - SI: the texture's byte SI at a3 + that
	move.b	(a3,d7.w),-(a5)		; MOVSB
	add.w	a0,d2			; DX += step
	add.w	a2,d5			; BP += step: X the carry
	addx.w	d6,d0			; AX += step + carry
	subq.w	#1,d1
	bne.s	.pass
	eori.w	#$7fff,d5
	eori.w	#$7fff,d7
	addq.w	#1,d7
	movea.w	d7,a4			; SI past the last texel
	move.w	(sp)+,d7		; the count
	add.w	(sp)+,d7
	movea.w	d7,a5			; DI: the start + count
	movem.l	(sp)+,d4/a2-a3		; DS back (SS:[7D4h])
	movea.l	(F_CS,sp),a0
	subq.w	#1,($7ffe-Y,a3)		; DEC [7CFh]
	EDGE	$07bf,$0304,$07bb,$030a
	EDGE	$07c1,$0310,$07bd,$0316
	EDGE	$07b9,$031c,$07b7,$0322
	EDGE	$07cb,$0328,$07c7,$032e
	EDGE	$07cd,$0334,$07c9,$033a
	EDGE	$07c5,$0340,$07c3,$0346
	move.w	($7ffe-Y,a3),d1		; CX
	move.w	(-LEFT_IP-1,a0),d7
	bsr	tf_cmp
	ble.s	.left
	move.w	(-RIGHT_IP-1,a0),d7
	bsr	tf_cmp
	ifd	UW_SYNC
	bgt	tf_out			; the head with CMP CX,right's flags, to poll
	else
	bgt	tf_line			; the head with CMP CX,right's flags (tf_out)
	endif
	moveq	#EXIT_R,d7
	bra.s	tf_ret
.left:	moveq	#EXIT_L,d7
tf_ret:	lea	(F_SIZE,sp),sp
	rts

; a scanline not handled: declined at the first, else the loop head
tf_out:	tst.b	(F_DONE,sp)
	lea	(F_SIZE,sp),sp
	beq.s	tf_no
	moveq	#HEAD_ID,d7
	rts
tf_no:	moveq	#0,d7
	rts

; CMP CX,d7.w: its flags into the state block, the CCR its own; d6 scratch
tf_cmp:	move.w	d1,d6
	sub.w	d7,d6
	move.b	d6,G_PF(a6)
	eor.w	d1,d6
	eor.w	d7,d6
	move.b	d6,G_AF(a6)
	cmp.w	d7,d1
	move.w	ccr,G_FL(a6)
	rts

; d7.w a segment: C set if it meets the VGA window (9001h-BFFFh) or is below the cell
; caches' limit; d4 scratch
tf_seg:	cmp.w	smc_seg_limit,d7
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
tf_apart:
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
