; Native compute rows (annotations/hle.csv kind compute, resume continue; the contract of
; docs/native-compute.md, tools/compute_oracle.py), on the generated state-block equates;
; the form of X-Wing's src/runtime/compute_*.s at b7314849. Owner decision 2026-12-02
; (docs/design.md, "S13 speed items"): the renderer's hot loops as natives. Each does
; the original's reads and writes in its order through guest memory, offsets wrapping at
; 16 bits as the generated code's; no flag is live at any of their continuations
; (translator liveness).
;
; rt_hle_table_span: UW.EXE+0112C..+0113E, the filler's span loop through a row table, to
; its continuation at +01140 (MOV DS,SS:[7D4h]). Its operands are written by the filler
; at +00FDA before the loop (annotations/self-modifying.csv): the mask at CS:0830h and
; the steps at CS:0838h (BP) and CS:083Ch (DX, with BP's carry). Each pass, CX times
; (0: 65536): BX = DX and mask; AL = SS:[SI] (LODSB SS:); AL = DS:[BX + AL] (XLAT);
; ES:[DI] = AL (STOSB); SI, DI + 1; BP += step; DX += step + carry; LOOP. Left as the
; original leaves them: CX 0, AL the last byte stored (AH kept), BX the last pass's.
; Declined (d7 = 0) before any write: TF or DF set; SI or DI plus the count past
; 10000h (the pointers here do not wrap).
;
; rt_hle_shade_run: UW.EXE+01867..+01873, a run of the view buffer remapped through the
; shade table at ES:696Eh (ES 06E7h, DH the shade), to its continuation at +01875 (POP
; ES). Each pass, CX times (0: 65536): DL = DS:[DI]; BX = DX; BH = ES:[BX + 696Eh];
; DS:[DI] = BH; DI + 1; LOOP. Left: CX 0, DL the last byte read, BX the last pass's.
; Declined: TF set; DI plus the count past 10000h.
;
; rt_hle_shade_dither: UW.EXE+0195E..+0197A, the run remapped through two alternating
; shade rows (DH, then CH, each stepped by BP after its byte), through ES:[BX + SI], to
; its continuation at +0197C (POP ES; both of the loop's exits reach it). AX bytes (0:
; 65536): BL = DS:[DI]; BH = DH (CH on odd passes); BH = ES:[BX + SI]; DS:[DI] = BH;
; DX (CX) += BP; DI + 1; AX - 1. Left: AX 0, BX the last pass's. Declined: TF set; DI
; plus the count past 10000h.
;
; ABI (docs/native-compute.md): d0-d3 AX CX DX BX, d4/d5 SP/BP xor 7FFFh,
; a4/a5 SI/DI, a1/a2/a3 ES/SS/DS bases, a6 TOP (guest byte L at TOP - L);
; d6.l = CS at entry; d6, d7, a0 scratch.

	include	"equates.i"

	xdef	rt_hle_table_span
	xdef	rt_hle_shade_run
	xdef	rt_hle_shade_dither

	section	.text,code

TS_MASK	equ	$0830			; AND BX,mask
TS_BP	equ	$0838			; ADD BP,step
TS_DX	equ	$083c			; ADC DX,step
SHADES	equ	$696e			; the shade table's offset in ES

; d7.l = the count less one (a 16-bit count, 0: 65536) plus the 16-bit offset in `\1`:
; above FFFFh the run crosses its segment's end
	macro	RUNEND
	moveq	#0,d7
	move.w	\2,d7
	subq.l	#1,d7
	and.l	#$ffff,d7
	moveq	#0,d6
	move.w	\1,d6
	add.l	d6,d7
	endm

rt_hle_table_span:
	tst.b	G_TF(a6)
	bne	ts_no
	tst.b	G_DF(a6)
	bne	ts_no
	move.l	d6,a0			; CS
	RUNEND	a4,d1			; SI's last
	cmp.l	#$ffff,d7
	bhi	ts_no
	RUNEND	a5,d1			; DI's last
	cmp.l	#$ffff,d7
	bhi	ts_no
	move.l	a0,d6
	lsl.l	#4,d6
	movea.l	a6,a0
	suba.l	d6,a0			; CS's byte IP at a0 - IP
	movem.l	d4/a1-a2,-(sp)
	move.w	a4,-(sp)		; SI at entry
	move.w	a5,-(sp)		; DI at entry
	move.w	d1,-(sp)		; the count
	move.w	(-TS_MASK-1,a0),d4	; the mask
	move.w	(-TS_DX-1,a0),d6	; DX's step
	move.w	(-TS_BP-1,a0),d7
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
	movem.l	(sp)+,d4/a1-a2
	moveq	#1,d7
	rts
ts_no:	moveq	#0,d7
	rts

rt_hle_shade_run:
	tst.b	G_TF(a6)
	bne	sr_no
	RUNEND	a5,d1			; DI's last
	cmp.l	#$ffff,d7
	bhi	sr_no
	move.l	a5,-(sp)		; DI at entry (its low word)
	move.w	d1,-(sp)		; the count
	moveq	#0,d7
	move.w	a5,d7
	lea	($7fff,a3),a0
	suba.l	d7,a0			; DS:DI
.pass:	move.b	(a0),d2			; DL = DS:[DI]
	move.w	d2,d3			; BX = DX
	move.w	d2,d7
	add.w	#SHADES,d7
	eori.w	#$7fff,d7
	move.b	(a1,d7.w),d6		; ES:[BX + 696Eh]
	move.b	d6,(a0)			; DS:[DI] = BH
	subq.l	#1,a0			; DI + 1
	subq.w	#1,d1
	bne.s	.pass
	lsl.w	#8,d6
	move.b	d3,d6
	move.w	d6,d3			; BH the last byte stored
	move.w	(sp)+,d7		; the count
	move.l	(sp)+,a5
	add.w	d7,a5			; DI + count (its low word)
	moveq	#1,d7
	rts
sr_no:	moveq	#0,d7
	rts

rt_hle_shade_dither:
	tst.b	G_TF(a6)
	bne	sd_no
	RUNEND	a5,d0			; DI's last
	cmp.l	#$ffff,d7
	bhi	sd_no
	move.l	a5,-(sp)		; DI at entry (its low word)
	move.w	d0,-(sp)		; the count
	moveq	#0,d7
	move.w	a5,d7
	lea	($7fff,a3),a0
	suba.l	d7,a0			; DS:DI
	move.w	d5,d6
	eori.w	#$7fff,d6		; BP
.even:	move.w	d2,d3			; BH = DH
	move.b	(a0),d3			; BL = DS:[DI]
	move.w	d3,d7
	add.w	a4,d7			; BX + SI
	eori.w	#$7fff,d7
	move.b	(a1,d7.w),(a0)		; DS:[DI] = ES:[BX + SI]
	subq.l	#1,a0			; DI + 1
	add.w	d6,d2			; DX += BP
	subq.w	#1,d0
	beq.s	.out
	move.w	d1,d3			; BH = CH
	move.b	(a0),d3
	move.w	d3,d7
	add.w	a4,d7
	eori.w	#$7fff,d7
	move.b	(a1,d7.w),(a0)
	subq.l	#1,a0
	add.w	d6,d1			; CX += BP
	subq.w	#1,d0
	bne.s	.even
.out:	move.b	(1,a0),d7		; the last byte stored
	lsl.w	#8,d7
	move.b	d3,d7
	move.w	d7,d3			; BX: BH it, BL the byte read
	move.w	(sp)+,d7		; the count
	move.l	(sp)+,a5
	add.w	d7,a5			; DI + count (its low word)
	moveq	#1,d7
	rts
sd_no:	moveq	#0,d7
	rts
