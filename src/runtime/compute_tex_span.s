; Native compute row (annotations/hle.csv kind compute, resume continue; the contract of
; docs/native-compute.md, tools/compute_oracle.py), on the generated state-block equates;
; the form of X-Wing's src/runtime/compute_*.s at b7314849. Owner decision 2026-12-02
; (docs/design.md, "S13 speed items"): the renderer's hot loops as natives.
;
; rt_hle_tex_span: UW.EXE+00BDF..+00BF5, the textured span loop of the polygon filler at
; +00ADA, to its continuation at +00BF7 (MOV DS,SS:[7D4h]). Its four operands are
; written by the filler before the loop (self-modified, annotations/self-modifying.csv):
; the mask at CS:02E3h and the steps at CS:02ECh (DX), CS:02F0h (BP) and CS:02F3h (AX,
; with BP's carry). Each pass, CX times (0: 65536):
;   BL = DH; SI = (AX and mask) + BX; ES:[DI] = DS:[SI]; SI, DI + 1 (MOVSB, DF clear);
;   DX += step; BP += step; AX += step + carry; LOOP.
; Here: the operands read once, then the same reads and writes in the original's order
; through guest memory; offsets wrap at 16 bits as the generated code's. The registers
; as the original leaves them: CX 0, SI one past the last byte read, DI its entry value
; plus the count, BL the last DH. No flag is live at the continuation (translator
; liveness: the next flag reads follow DEC and ADD, which set every flag the loop sets).
;
; Declined (d7 = 0) before any write: TF or DF set; the span crossing ES's 64 KiB end
; (DI plus the count past 10000h: the destination pointer here does not wrap).
;
; ABI (docs/native-compute.md): d0-d3 AX CX DX BX, d4/d5 SP/BP xor 7FFFh,
; a4/a5 SI/DI, a1/a2/a3 ES/SS/DS bases, a6 TOP (guest byte L at TOP - L);
; d6.l = CS at entry; d6, d7, a0 scratch.

	include	"equates.i"

	xdef	rt_hle_tex_span

	section	.text,code

MASK_IP	equ	$02e3			; AND SI,mask
DX_IP	equ	$02ec			; ADD DX,step
BP_IP	equ	$02f0			; ADD BP,step
AX_IP	equ	$02f3			; ADC AX,step

rt_hle_tex_span:
	tst.b	G_TF(a6)
	bne	.no
	tst.b	G_DF(a6)
	bne	.no
	lsl.l	#4,d6
	movea.l	a6,a0
	suba.l	d6,a0			; a0: CS's byte IP at a0 - IP
	moveq	#0,d7
	move.w	d1,d7
	subq.l	#1,d7
	and.l	#$ffff,d7		; the count less one (CX 0: FFFFh)
	moveq	#0,d6
	move.w	a5,d6
	add.l	d6,d7			; the last DI
	cmp.l	#$ffff,d7
	bhi	.no
	movem.l	d4/a1-a2,-(sp)
	move.w	a5,-(sp)		; DI at entry
	move.w	d1,-(sp)		; the count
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
	eori.w	#$7fff,d7		; 7FFFh - SI: DS's byte SI at a3 + that
	move.b	(a3,d7.w),-(a5)		; MOVSB
	add.w	a0,d2			; DX += step
	add.w	a2,d5			; BP += step: X the carry
	addx.w	d6,d0			; AX += step + carry
	subq.w	#1,d1
	bne.s	.pass
	eori.w	#$7fff,d5
	eori.w	#$7fff,d7
	addq.w	#1,d7
	movea.w	d7,a4			; SI past the last byte read
	move.w	(sp)+,d7		; the count
	add.w	(sp)+,d7
	movea.w	d7,a5			; DI: entry + count
	movem.l	(sp)+,d4/a1-a2
	moveq	#1,d7
	rts
.no:	moveq	#0,d7
	rts
