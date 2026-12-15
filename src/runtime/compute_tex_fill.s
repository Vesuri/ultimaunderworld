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
; Native form (AGENTS.md, the native-code rule): the six edges are 32-bit accumulators
; (hi:lo, each step one ADD.L), the left and right x in a1 and a2 from one scanline to the
; next, the other four in the frame; the mask (complemented) in d4 and the texture's base
; in a3 for the whole call, the registers they displace (SP and the ES, SS and DS bases)
; saved in the frame once. A scanline's checks and its commit share SI, DI and CX; the
; span's steps, once divided, stay in the registers the span uses (a zero-width scanline
; draws its one pixel with the steps as they stand, from the frame). Y, the edges and the span's patched operands (once a scanline
; computed them) go back to guest memory once, at the exit or the head's resume: nothing
; observes a row's intermediate state (docs/native-compute.md), and the texture, which the
; spans read, is declined where its 64 KiB meets the variables or the operands. The row
; table is read live each scanline. Offsets wrap at 16 bits as the generated code's. Every
; flag is live at the hook (the end's RETF, the edge calls): the exits and the head have
; CMP CX's, built at the exit; the end INC CX's with the CF of the ADD to CS:02F3h's value
; (or of the SUB that left CX 0).
; Resumes (d7): 1 +00C5B, 2 +00C63, 3 +00C9C (the endpoints ascending), 4 +00B7E (the
; first of the root loop heads) at the start of a scanline it does not handle after one
; it did; the hook there declines that scanline, and the generated code runs it (a divide
; error included).
; Declined (d7 = 0) before any write: TF or DF set; DS not SS:[7D4h]; ES (the view
; buffer) or the texture's segment in the VGA window, or below the cell caches' segment
; limit (the generated load's check); ES in the EMS frame (D001h or above); ES's 64 KiB
; meeting the variables, the patched operands or SS:[7D4h]; the texture's 64 KiB meeting
; the variables or the operands; and at its first scanline what it does not handle: a
; divide error (a difference of 8000h over CX FFFFh) or a span past ES's 64 KiB end. With
; the texture at D001h or above, rt_ems_seg_read runs once for it, as the generated load's
; check does, before its first byte is read.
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
EXIT_R	equ	1			; +00C5B
EXIT_END	equ	2		; +00C63
EXIT_L	equ	3			; +00C9C
HEAD_ID	equ	4			; +00B7E

F_CS	equ	0			; CS's byte IP at F_CS - IP
F_ES8	equ	4			; ES's base + 8000h: ES:DI + 1 is F_ES8 - DI
F_TSEG	equ	8
F_EMS	equ	10			; rt_ems_seg_read run, or not needed
F_OPS	equ	11			; a scanline computed the span's steps
F_E	equ	12			; the six edges, hi:lo longs (E_UL .. E_XR; E_XL, E_XR in a1, a2)
F_S	equ	36			; their steps, hi:lo longs
F_Y	equ	60
F_Y0	equ	62			; Y at entry: a scanline done once Y differs
F_LEFT	equ	64			; CS:034Eh, CS:0354h
F_RIGHT	equ	66
F_DXS	equ	68			; the span's steps: CS:02ECh, CS:02F3h, CS:02F0h
F_AXS	equ	70
F_BPS	equ	72
F_K	equ	76			; d4 (SP), a1-a3 (the ES, SS and DS bases) at entry
F_DSB	equ	88			; DS's base (F_K's last)
F_SIZE	equ	92

; the edges: [hi]:[lo] += CS:hi_ip:lo_ip
E_UL	equ	0			; [7BBh]:[7BFh] += CS:030Ah:0304h
E_VL	equ	4			; [7BDh]:[7C1h] += CS:0316h:0310h
E_XL	equ	8			; [7B7h]:[7B9h] += CS:0322h:031Ch
E_UR	equ	12			; [7C7h]:[7CBh] += CS:032Eh:0328h
E_VR	equ	16			; [7C9h]:[7CDh] += CS:033Ah:0334h
E_XR	equ	20			; [7C3h]:[7C5h] += CS:0346h:0340h

; an edge and its step into the frame: k, hi, lo, hi_ip, lo_ip (a0 CS's base, a3 DS's)
	macro	EDGE_IN
	move.w	($7ffe-\2,a3),d7
	swap	d7
	move.w	($7ffe-\3,a3),d7
	move.l	d7,(F_E+\1,sp)
	move.w	(-\4-1,a0),d7
	swap	d7
	move.w	(-\5-1,a0),d7
	move.l	d7,(F_S+\1,sp)
	endm

; an edge back to its variables: k, hi, lo (a0 the frame)
	macro	EDGE_OUT
	move.l	(F_E+\1,a0),d7
	move.w	d7,($7ffe-\3,a3)
	swap	d7
	move.w	d7,($7ffe-\2,a3)
	endm

; an edge stepped: ADD lo, ADC hi
	macro	EDGE_STEP
	move.l	(F_S+\1,sp),d7
	add.l	d7,(F_E+\1,sp)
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
	bcs	.no
	cmp.w	#$d001,d7
	bcc	.no			; ES in the EMS frame
	move.w	($7ffe-TEXSEG,a3),d7
	bsr	tf_seg
	bcs	.no
	; ES's 64 KiB apart from the variables, the patched operands and SS:[7D4h]
	movea.w	G_ES(a6),a0
	move.w	G_DS(a6),d7
	move.l	#VARS_LO,d4
	move.l	#VARS_HI,d5
	bsr	tf_apart
	bcs	.no
	move.l	(sp),d7			; CS
	move.l	#OPS_LO,d4
	move.l	#OPS_HI,d5
	bsr	tf_apart
	bcs	.no
	move.w	G_SS(a6),d7
	move.l	#DSWORD,d4
	move.l	#DSWORD+1,d5
	bsr	tf_apart
	bcs	.no
	; the texture's apart from the variables and the operands (stale while the loop runs)
	movea.w	($7ffe-TEXSEG,a3),a0
	move.w	G_DS(a6),d7
	move.l	#VARS_LO,d4
	move.l	#VARS_HI,d5
	bsr	tf_apart
	bcs	.no
	move.l	(sp),d7			; CS
	move.l	#OPS_LO,d4
	move.l	#OPS_HI,d5
	bsr	tf_apart
	bcs	.no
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
	clr.b	(F_OPS,sp)
	move.w	($7ffe-TEXSEG,a3),d7
	move.w	d7,(F_TSEG,sp)
	cmp.w	#$d001,d7
	scs	(F_EMS,sp)		; below the EMS frame: no rt_ems_seg_read
	EDGE_IN	E_UL,$07bb,$07bf,$030a,$0304
	EDGE_IN	E_VL,$07bd,$07c1,$0316,$0310
	EDGE_IN	E_XL,$07b7,$07b9,$0322,$031c
	EDGE_IN	E_UR,$07c7,$07cb,$032e,$0328
	EDGE_IN	E_VR,$07c9,$07cd,$033a,$0334
	EDGE_IN	E_XR,$07c3,$07c5,$0346,$0340
	move.w	($7ffe-Y,a3),d7
	move.w	d7,(F_Y,sp)
	move.w	d7,(F_Y0,sp)
	move.w	(-LEFT_IP-1,a0),(F_LEFT,sp)
	move.w	(-RIGHT_IP-1,a0),(F_RIGHT,sp)
	move.w	(-DX_IP-1,a0),(F_DXS,sp)
	move.w	(-AX_IP-1,a0),(F_AXS,sp)
	move.w	(-BP_IP-1,a0),(F_BPS,sp)
	movem.l	d4/a1-a3,(F_K,sp)	; SP and the bases: the constants take their registers
	move.l	a1,d7
	add.l	#$8000,d7
	move.l	d7,(F_ES8,sp)
	move.w	(-MASK_IP-1,a0),d4
	not.w	d4			; NOT the mask
	moveq	#0,d6
	move.w	(F_TSEG,sp),d6
	lsl.l	#4,d6
	neg.l	d6
	add.l	a6,d6
	sub.l	#$7fff+$8000,d6
	movea.l	d6,a3			; the texture's base - 8000h (an unsigned .l index of NOT SI)
	movea.l	(F_E+E_XL,sp),a1	; the left x
	movea.l	(F_E+E_XR,sp),a2	; the right x

; ---- a scanline: checked first, no guest state changed ----
tf_line:
	move.w	#$7ffe-ROWS,d7
	sub.w	(F_Y,sp),d7
	sub.w	(F_Y,sp),d7		; 7FFEh - (2 Y + 95Eh), at 16 bits
	movea.l	(F_DSB,sp),a0
	move.w	(a0,d7.w),d7		; the row's offset
	move.l	a1,d6
	swap	d6			; SI
	add.w	d6,d7
	movea.w	d7,a0			; DI, for the scanline (a5 the guest's until it is taken)
	move.l	a2,d7
	swap	d7
	sub.w	d6,d7			; CX
	beq.s	tf_go1			; no divide, the end
	cmp.w	#$ffff,d7
	beq	tf_ff
	move.w	a0,d6			; DI (16 bits)
	addq.w	#1,d7
	ble.s	.ok			; the end, no span
	add.w	d7,d6
	bcc.s	.ok
	bne	tf_out			; the span past ES's end
.ok:	subq.w	#1,d7			; CX
tf_si:	move.l	a1,d6
	swap	d6			; SI

; ---- the scanline, the original's (d6 SI, d7 CX, a0 DI) ----
tf_go1:	movea.w	d6,a4			; SI = [7B7h]
	movea.l	a0,a5			; DI
	move.w	d7,d1			; CX
	beq	.zero
	move.w	(F_E+E_UR,sp),d7
	sub.w	(F_E+E_UL,sp),d7
	ext.l	d7
	divs.w	d1,d7
	movea.w	d7,a0			; DX's step, for the span
	move.w	d7,(F_DXS,sp)		; CS:02ECh, DX's step
	move.w	(F_E+E_VR,sp),d7
	sub.w	(F_E+E_VL,sp),d7
	ext.l	d7
	divs.w	d1,d7
	move.w	d7,d6			; CS:02F3h, AX's step
	swap	d7			; the remainder
	ext.l	d7
	asl.l	#8,d7
	asl.l	#7,d7			; r shl 15 (SAR DX,1; RCR AX,1)
	divs.w	d1,d7
	ext.l	d7			; CWD
	add.l	d7,d7			; SHL AX,1; RCL DX,1
	move.w	d7,d0			; AX
	move.w	d7,(F_BPS,sp)		; CS:02F0h, BP's step
	swap	d7
	move.w	d7,d2			; DX
	st	(F_OPS,sp)
	add.w	d7,d6			; CS:02F3h + DX
	move.w	d6,(F_AXS,sp)
	bra.s	.skip
.zero:	movea.w	(F_DXS,sp),a0		; CX 0: one pass, the steps as they stand (X kept)
	move.w	(F_AXS,sp),d6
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
	moveq	#EXIT_END,d7
	bra	tf_ret
.span:	move.w	(F_E+E_VL,sp),d0	; AX = [7BDh]
	move.w	(F_E+E_UL,sp),d2	; DX = [7BBh]
	move.w	(F_E+E_VL+2,sp),d5	; BP = [7C1h] (raw in the loop)
	tst.b	(F_EMS,sp)
	beq	tf_ems
tf_span:
	moveq	#0,d7
	move.w	a5,d7			; DI
	movea.l	(F_ES8,sp),a5
	suba.l	d7,a5			; ES:DI + 1 for the predecrement
	movea.w	(F_BPS,sp),a4		; BP's step (a4 free in the loop)
	not.w	d0			; NOT AX: NOT (AX and mask) = NOT AX or NOT mask
	subq.w	#1,d1			; the passes - 1 (DBF); d7's upper word 0
.pass:	move.w	d0,d7
	or.w	d4,d7			; NOT (AX and the mask)
	move.w	d2,d3
	lsr.w	#8,d3			; BX = DH
	sub.w	d3,d7			; NOT SI: the texture's byte SI at a3 + that
	move.b	(a3,d7.l),-(a5)		; MOVSB
	add.w	a0,d2			; DX += step
	add.w	a4,d5			; BP += step: X the carry
	subx.w	d6,d0			; NOT AX -= step + carry: NOT (AX + step + carry)
	dbf	d1,.pass
	clr.w	d1			; CX 0
	eori.w	#$7fff,d5		; BP, the ABI's form
	not.w	d0			; AX
	not.w	d7
	addq.w	#1,d7
	movea.w	d7,a4			; SI past the last texel
	move.l	(F_ES8,sp),d7
	sub.l	a5,d7
	movea.w	d7,a5			; DI past the span
	move.w	(F_Y,sp),d1
	subq.w	#1,d1			; DEC [7CFh]
	move.w	d1,(F_Y,sp)		; CX
	EDGE_STEP	E_UL
	EDGE_STEP	E_VL
	adda.l	(F_S+E_XL,sp),a1	; the left x
	EDGE_STEP	E_UR
	EDGE_STEP	E_VR
	adda.l	(F_S+E_XR,sp),a2	; the right x
	cmp.w	(F_LEFT,sp),d1
	ble.s	.left
	cmp.w	(F_RIGHT,sp),d1
	ifd	UW_SYNC
	bgt	tf_out			; the head with CMP CX,right's flags, to poll
	else
	bgt	tf_line			; the head with CMP CX,right's flags (tf_out)
	endif
	move.w	(F_RIGHT,sp),d7
	bsr	tf_cmp
	moveq	#EXIT_R,d7
	bra.s	tf_ret
.left:	move.w	(F_LEFT,sp),d7
	bsr	tf_cmp
	moveq	#EXIT_L,d7
tf_ret:	move.l	a1,(F_E+E_XL,sp)
	move.l	a2,(F_E+E_XR,sp)
	movem.l	(F_K,sp),d4/a1-a3	; SP and the bases back
	bsr	tf_wb
	lea	(F_SIZE,sp),sp
	rts

; a scanline not handled: declined at the first, else the loop head with CMP CX,right's
; flags (CX the last Y)
tf_out:	move.w	(F_Y,sp),d7
	cmp.w	(F_Y0,sp),d7
	beq.s	.none
	move.w	(F_RIGHT,sp),d7
	bsr	tf_cmp
	moveq	#HEAD_ID,d7
	bra.s	tf_ret
.none:	movem.l	(F_K,sp),d4/a1-a3
	lea	(F_SIZE,sp),sp
tf_no:	moveq	#0,d7
	rts

; CX FFFFh: CX + 1 is 0, the end, after the divides
tf_ff:	move.w	(F_E+E_UR,sp),d6
	sub.w	(F_E+E_UL,sp),d6
	cmp.w	#$8000,d6
	beq	tf_out			; IDIV of 8000h by FFFFh
	move.w	(F_E+E_VR,sp),d6
	sub.w	(F_E+E_VL,sp),d6
	cmp.w	#$8000,d6
	beq	tf_out
	bra	tf_si

; the texture in the EMS frame, its first span: its frame pages, as its load copies them in
tf_ems:	st	(F_EMS,sp)
	move.w	G_DS(a6),-(sp)
	move.w	(F_TSEG+2,sp),G_DS(a6)
	jsr	rt_ems_seg_read		; the texture's frame pages, as its load copies them in (read only)
	move.w	(sp)+,G_DS(a6)
	bra	tf_span

; the frame back to guest memory: Y, the edges, the span's operands once computed (a3
; DS's base; d6, a0 scratch, d7 kept)
tf_wb:	move.l	d7,-(sp)
	lea	(8,sp),a0		; the frame
	move.w	(F_Y,a0),($7ffe-Y,a3)
	EDGE_OUT	E_UL,$07bb,$07bf
	EDGE_OUT	E_VL,$07bd,$07c1
	EDGE_OUT	E_XL,$07b7,$07b9
	EDGE_OUT	E_UR,$07c7,$07cb
	EDGE_OUT	E_VR,$07c9,$07cd
	EDGE_OUT	E_XR,$07c3,$07c5
	tst.b	(F_OPS,a0)
	beq.s	.done
	move.w	(F_DXS,a0),d6
	move.w	(F_AXS,a0),d7
	swap	d7
	move.w	(F_BPS,a0),d7
	movea.l	(F_CS,a0),a0
	move.w	d6,(-DX_IP-1,a0)	; CS:02ECh
	move.w	d7,(-BP_IP-1,a0)	; CS:02F0h
	swap	d7
	move.w	d7,(-AX_IP-1,a0)	; CS:02F3h
.done:	move.l	(sp)+,d7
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

; C set if the 64 KiB of segment a0.w meet segment d7.w's bytes d4.l..d5.l (inclusive);
; d4, d5 kept
tf_apart:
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
