; Native compute row (annotations/hle.csv kind compute, a return row whose range starts
; below its entry: hle.csv start; the contract of docs/native-compute.md,
; tools/compute_oracle.py), on the generated state-block equates; the form of
; X-Wing's src/runtime/compute_*.s at b7314849.
; Owner decision 2026-12-02 (docs/design.md, "S13 speed items"): the span fillers as whole-routine natives.
;
; rt_hle_shade_pass: UW.EXE+01877, the shading pass over the view buffer (called from
; +06C01), to its RET at +01824. Each record of DS:SI, five words w0-w4 (LODSW):
;   w0's top bit set: CS:[0F25h] = w0, AX = w0 shl 1 (its flags), SI + 2, the RET;
;   else CS:[0F25h] = w0, DI = SS:[2 w0 + 95Eh] + the start x, the run from x0 = w1 to
;   x1 = w2 with shades s0 = w3 to s1 = w4 (swapped when w2 < w1, signed), its count
;   |w2 - w1| + 1; SS:[0B0Ah] = s0, SS:[0B0Ch] = the start x; then by s1 - s0:
;   0: jmp cs:[0F27h], here +01856 (annotations/code-vars.csv): DH = s0, DS = SS:[95Ah]
;     (the view buffer), ES the shade table's segment (+01862's MOV AX), each byte
;     through ES:[(DH, the byte) + 696Eh] in place; AX that segment, CX 0;
;   else: the step |s1 - s0| / count as 8.8 (IDIV, then DIV of the remainder; negated
;     for a falling shade), jmp cs:[0F29h], here +0193D: BP = 2 steps, the two shade
;     words (s0, 80h) - 40h and + 40h swapped by w0's bit 0 (SHR CS:[0F25h],1), the
;     bytes through ES:[BX + 696Eh] alternately with each, each word stepped by BP after
;     its byte; AX 0.
; Both runs push DS and ES (the graded run SI between), so the words below SP are left
; as the last run's pushes leave them. Each record's reads and writes come in the
; original's order through guest memory; offsets wrap at 16 bits as the generated
; code's.
; Resumes (d7): 1 the RET, with the flags of the SHL (all live there); 5 the loop head
; +01877 (the row's resumes: the RET, then its root loop heads ascending), at the start
; of a record it does not handle after one it did, with the flags the last run leaves
; (a shade run: CF 0 from the SUB, the rest from its last INC DI; a graded run: CF from
; its last ADD, the rest from DEC AX to 0); the hook there declines that record, and the
; generated code runs it (an exact divide error included).
; Declined (d7 = 0) before any write: TF or DF set; the routine words not +01856 and
; +0193D; SP below 6; DS (the records) in the VGA window; the view buffer's or a shade
; table's segment in the VGA window or below the cell caches' segment limit (the
; generated load's cell-cache check), a shade table's at D001h or above; and at its first
; record what it does not handle: a record past SI's 64 KiB end, a count of 8000h or
; more, a run past DS's 64 KiB end, or a divide error (s1 - s0 8000h with a count that
; does not divide 32768). With the view buffer at D001h or above, rt_ems_seg runs once
; for it, as the generated load's check does, before the first byte stored.
;
; In the sync image (UW_SYNC) one record a call, then the loop head's resume: the row keeps
; its head in the sync set (annotations/hle.csv sync head; owner, 2026-12-03), where the
; generated code polls and enters it again. Production runs the loop whole.
;
; ABI (docs/native-compute.md): d0-d3 AX CX DX BX, d4/d5 SP/BP xor 7FFFh,
; a4/a5 SI/DI, a1/a2/a3 ES/SS/DS bases, a6 TOP (guest byte L at TOP - L);
; d6.l = CS at entry; d6, d7, a0 scratch.

	include	"equates.i"

	xdef	rt_hle_shade_pass
	xref	rt_ems_seg,smc_seg_limit

	section	.text,code

SP_F25	equ	$0f25			; the record's first word (CS:0F25h)
SP_F27	equ	$0f27			; the shade run's routine word
SP_F29	equ	$0f29			; the graded run's
SP_RUN	equ	$0f56			; +01856
SP_GRAD	equ	$103d			; +0193D
SP_SEG1	equ	$0f63			; +01862's MOV AX,imm: the shade table's segment
SP_SEG2	equ	$1057			; +01956's MOV BX,imm
VIEW	equ	$095a			; SS: the view buffer's segment
ROWS	equ	$095e			; SS: the row offsets
SHADES	equ	$696e			; the shade table's offset
S0	equ	$0b0a			; SS: s0
X0	equ	$0b0c			; SS: the start x
LOOP_ID	equ	5			; resume +01877

F_ES	equ	0			; ES's base at entry
F_CS	equ	4			; CS's byte IP at F_CS - IP
F_VIEW	equ	8			; the view buffer's base
F_T1	equ	12			; the shade tables' bases
F_T2	equ	16
F_W0	equ	20			; the record: w0, the start x, the BP word, s0
F_XS	equ	22
F_BPV	equ	24
F_S0	equ	26
F_DIFF	equ	28			; s1 - s0
F_CNT	equ	30
F_DI	equ	32			; the run's first DI
F_STEP	equ	34			; the graded run's step (BX)
F_SEG1	equ	36
F_VSEG	equ	38
F_DONE	equ	40			; a record stored
F_EMS	equ	41			; rt_ems_seg run
F_KIND	equ	42			; the last run: 1 shade, 2 graded
F_CF	equ	43			; the graded run's last carry
F_LAST	equ	44			; the shade run's DI before its last INC
F_SIZE	equ	46

rt_hle_shade_pass:
	tst.b	G_TF(a6)
	bne	sp_no
	tst.b	G_DF(a6)
	bne	sp_no
	lsl.l	#4,d6
	movea.l	a6,a0
	suba.l	d6,a0			; CS's byte IP at a0 - IP
	cmp.w	#SP_RUN,(-SP_F27-1,a0)
	bne	sp_no
	cmp.w	#SP_GRAD,(-SP_F29-1,a0)
	bne	sp_no
	move.w	d4,d6
	eori.w	#$7fff,d6
	cmp.w	#6,d6
	bcs	sp_no			; SP below 6: the pushes would wrap
	move.w	G_DS(a6),d7
	sub.w	#$9001,d7
	cmp.w	#$2fff,d7
	bcs	sp_no			; DS's 64 KiB meet A0000h-BFFFFh
	move.w	($7ffe-VIEW,a2),d7
	bsr	sp_seg
	bcs	sp_no
	move.w	(-SP_SEG1-1,a0),d7
	bsr	sp_seg
	bcs	sp_no
	cmp.w	#$d001,d7
	bcc	sp_no
	move.w	(-SP_SEG2-1,a0),d7
	bsr	sp_seg
	bcs	sp_no
	cmp.w	#$d001,d7
	bcc	sp_no
	lea	(-F_SIZE,sp),sp
	move.l	a1,(F_ES,sp)
	move.l	a0,(F_CS,sp)
	clr.w	(F_DONE,sp)		; F_DONE, F_EMS
	move.w	($7ffe-VIEW,a2),d7
	move.w	d7,(F_VSEG,sp)
	bsr	sp_base
	move.l	d6,(F_VIEW,sp)
	move.w	(-SP_SEG1-1,a0),d7
	move.w	d7,(F_SEG1,sp)
	bsr	sp_base
	move.l	d6,(F_T1,sp)
	move.w	(-SP_SEG2-1,a0),d7
	bsr	sp_base
	move.l	d6,(F_T2,sp)

; ---- a record: read and checked into the frame, no guest state changed ----
sp_rec:	move.w	a4,d7			; SI
	cmp.w	#$fffe,d7
	bhi	sp_out
	move.w	#$7ffe,d6
	sub.w	d7,d6			; w0's index in DS
	move.w	(a3,d6.w),d7		; w0
	bmi	sp_term
	move.w	d7,(F_W0,sp)
	move.w	a4,d7
	cmp.w	#$fff6,d7
	bhi	sp_out			; w1-w4 past DS's end
	move.w	(-2,a3,d6.w),d7		; w1
	move.w	(-4,a3,d6.w),a0		; w2
	cmp.w	a0,d7
	bgt.s	.swap			; w2 < w1 (signed)
	move.w	d7,(F_XS,sp)		; the start x w1, BP w2, s0 w3, s1 w4
	move.w	a0,(F_BPV,sp)
	move.w	(-6,a3,d6.w),(F_S0,sp)
	move.w	(-8,a3,d6.w),d6
	sub.w	(F_S0,sp),d6
	move.w	d6,(F_DIFF,sp)		; s1 - s0
	move.w	a0,d6
	sub.w	d7,d6			; w2 - w1
	bra.s	.count
.swap:	move.w	a0,(F_XS,sp)		; the start x w2, BP w1, s0 w4, s1 w3
	move.w	d7,(F_BPV,sp)
	move.w	(-8,a3,d6.w),(F_S0,sp)
	move.w	(-6,a3,d6.w),d6
	sub.w	(F_S0,sp),d6
	move.w	d6,(F_DIFF,sp)
	move.w	d7,d6
	sub.w	a0,d6			; w1 - w2
.count:	cmp.w	#$7ffe,d6
	bhi	sp_out			; a count of 8000h or more
	addq.w	#1,d6
	move.w	d6,(F_CNT,sp)
	move.w	(F_W0,sp),d7
	add.w	d7,d7
	add.w	#ROWS,d7
	move.w	#$7ffe,d6
	sub.w	d7,d6
	move.w	(a2,d6.w),d7		; SS:[2 w0 + 95Eh]
	add.w	(F_XS,sp),d7		; DI
	move.w	d7,(F_DI,sp)
	moveq	#0,d6
	move.w	d7,d6
	moveq	#0,d7
	move.w	(F_CNT,sp),d7
	add.l	d7,d6
	cmp.l	#$10000,d6
	bhi	sp_out			; the run past DS's end
	move.w	(F_DIFF,sp),d6
	beq.s	.commit
	bpl.s	.pos
	neg.w	d6
	bmi.s	.min			; s1 - s0 8000h
.pos:	moveq	#0,d7
	move.w	d6,d7
	divu.w	(F_CNT,sp),d7		; the quotient, the remainder above
	move.w	d7,d6			; q1
	clr.w	d7
	divu.w	(F_CNT,sp),d7		; the remainder's fraction (it is below the count)
	lsr.w	#8,d7
	lsl.w	#8,d6
	move.b	d7,d6			; BH q1, BL the fraction's high byte
	tst.w	(F_DIFF,sp)
	bpl.s	.step
	neg.w	d6
	bra.s	.step
.min:	move.l	#$8000,d7
	divu.w	(F_CNT,sp),d7
	swap	d7
	tst.w	d7
	bne	sp_out			; the DIV's remainder negative: a divide error
	swap	d7
	neg.w	d7			; IDIV's quotient of -8000h
	lsl.w	#8,d7			; BL 0
	neg.w	d7
	move.w	d7,d6
.step:	move.w	d6,(F_STEP,sp)

; ---- the commit: from here the record is the original's ----
.commit:
	st	(F_DONE,sp)
	movea.l	(F_CS,sp),a0
	move.w	(F_W0,sp),(-SP_F25-1,a0)	; CS:[0F25h] = w0
	move.w	(F_S0,sp),($7ffe-S0,a2)
	move.w	(F_XS,sp),($7ffe-X0,a2)
	move.w	d4,d6
	addq.w	#2,d6
	move.w	G_DS(a6),(-1,a2,d6.w)	; PUSH DS
	tst.b	(F_EMS,sp)
	bne.s	.ems
	cmp.w	#$d001,(F_VSEG,sp)
	bcs.s	.ems
	st	(F_EMS,sp)
	move.w	G_DS(a6),-(sp)
	move.w	(F_VSEG+2,sp),G_DS(a6)
	jsr	rt_ems_seg		; the view buffer's frame pages, as its load copies them in
	move.w	(sp)+,G_DS(a6)
.ems:	lea	(10,a4),a4		; SI past the record
	move.w	(F_XS,sp),d2		; DX the start x
	move.w	(F_BPV,sp),d5
	eori.w	#$7fff,d5		; BP
	move.w	(F_CNT,sp),d1		; CX the count
	moveq	#0,d7
	move.w	(F_DI,sp),d7
	movea.w	d7,a5			; DI
	movea.l	(F_VIEW,sp),a0
	adda.l	#$7fff,a0
	suba.l	d7,a0			; the view buffer's byte DI
	tst.w	(F_DIFF,sp)
	bne	sp_grad

; the shade run (+01856): PUSH ES, DH = s0, each byte through the table in place
	move.w	G_ES(a6),(1,a2,d6.w)	; PUSH ES (below DS's)
	move.w	(F_S0,sp),d7
	lsl.w	#8,d7
	move.b	d2,d7
	move.w	d7,d2			; DH s0, DL the start x's low byte
	movea.l	(F_T1,sp),a1
.run:	move.b	(a0),d2			; DL = DS:[DI]
	move.w	d2,d7
	add.w	#SHADES,d7
	eori.w	#$7fff,d7
	move.b	(a1,d7.w),d6		; BH = ES:[BX + 696Eh]
	move.b	d6,(a0)			; DS:[DI] = BH
	subq.l	#1,a0			; DI + 1
	subq.w	#1,d1
	bne.s	.run
	lsl.w	#8,d6
	move.b	d2,d6
	move.w	d6,d3			; BX: BH the last byte stored, BL the last read
	move.w	(F_SEG1,sp),d0		; AX the table's segment
	move.w	(F_CNT,sp),d7
	add.w	d7,a5			; DI + count (its low word)
	move.w	a5,d7
	subq.w	#1,d7
	move.w	d7,(F_LAST,sp)
	move.b	#1,(F_KIND,sp)
	ifd	UW_SYNC
	bra	sp_out			; the head, to poll
	else
	bra	sp_rec
	endif

; the graded run (+0193D)
sp_grad:
	move.w	a4,(1,a2,d6.w)		; PUSH SI
	move.w	G_ES(a6),(3,a2,d6.w)	; PUSH ES
	move.w	(F_STEP,sp),d5
	add.w	d5,d5			; SHL BP,1
	move.w	d5,-(sp)		; BP
	eori.w	#$7fff,d5
	move.w	(F_S0+2,sp),d7
	lsl.w	#8,d7
	move.b	#$80,d7			; BH s0, BL 80h
	move.w	d7,d3
	sub.w	#$40,d3			; BX - 40h
	move.w	d7,d6
	add.w	#$40,d6			; CX + 40h
	movea.l	(F_CS+2,sp),a1
	move.w	(F_W0+2,sp),d7
	lsr.w	#1,d7			; SHR CS:[0F25h],1: CF w0's bit 0
	move.w	d7,(-SP_F25-1,a1)
	btst	#0,(F_W0+3,sp)		; w0's low byte
	beq.s	.keep
	exg	d3,d6			; XCHG BX,CX
.keep:	move.w	d6,d1			; CX
	move.w	d3,d2			; DX = BX
	move.w	(F_CNT+2,sp),d0		; AX the count
	movea.l	(F_T2+2,sp),a1
	move.l	a4,-(sp)		; SI after the record (its low word)
	movea.w	#SHADES,a4		; SI 696Eh
	move.w	(4,sp),d6		; BP
.even:	move.w	d2,d3			; BH = DH
	move.b	(a0),d3			; BL = DS:[DI]
	move.w	d3,d7
	add.w	a4,d7			; BX + SI
	eori.w	#$7fff,d7
	move.b	(a1,d7.w),(a0)		; DS:[DI] = ES:[BX + SI]
	subq.l	#1,a0			; DI + 1
	add.w	d6,d2			; DX += BP
	scs	d7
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
	scs	d7
	subq.w	#1,d0
	bne.s	.even
.out:	move.b	d7,(F_CF+6,sp)		; the last ADD's carry
	move.b	(1,a0),d7		; the last byte stored
	lsl.w	#8,d7
	move.b	d3,d7
	move.w	d7,d3			; BX: BH it, BL the byte read
	movea.l	(sp)+,a4		; POP SI
	addq.l	#2,sp
	move.w	(F_CNT,sp),d7
	add.w	d7,a5			; DI + count (its low word)
	move.b	#2,(F_KIND,sp)
	ifd	UW_SYNC
	bra	sp_out			; the head, to poll
	else
	bra	sp_rec
	endif

; the last record: CS:[0F25h] = w0, AX = w0 shl 1, SI + 2, the RET
sp_term:
	movea.l	(F_CS,sp),a0
	move.w	d7,(-SP_F25-1,a0)
	move.w	d7,d0
	asl.w	#1,d0			; SHL AX,1
	move.w	ccr,G_FL(a6)
	move.b	d0,G_PF(a6)
	addq.l	#2,a4
	movea.l	(F_ES,sp),a1
	lea	(F_SIZE,sp),sp
	moveq	#1,d7
	rts

; a record not handled: declined at the first, else the loop head with the last run's flags
sp_out:	tst.b	(F_DONE,sp)
	beq.s	.none
	cmp.b	#1,(F_KIND,sp)
	bne.s	.grad
	move.w	(F_LAST,sp),d7
	move.w	d7,d6
	addq.w	#1,d6			; INC DI
	move.w	ccr,-(sp)
	move.w	(sp)+,G_FL(a6)
	andi.w	#$000e,G_FL(a6)		; CF (and X) 0 from the SUB
	move.b	d6,G_PF(a6)
	eor.w	d6,d7
	eori.w	#1,d7
	move.b	d7,G_AF(a6)
	bra.s	.loop
.grad:	moveq	#$04,d7			; DEC AX to 0: ZF, the rest 0
	tst.b	(F_CF,sp)
	beq.s	.zf
	moveq	#$15,d7			; and CF (X) from the last ADD
.zf:	move.w	d7,G_FL(a6)
	clr.b	G_PF(a6)
	clr.b	G_AF(a6)
.loop:	movea.l	(F_ES,sp),a1
	lea	(F_SIZE,sp),sp
	moveq	#LOOP_ID,d7
	rts
.none:	movea.l	(F_ES,sp),a1
	lea	(F_SIZE,sp),sp
sp_no:	moveq	#0,d7
	rts

; d7.w a segment: C set if it meets the VGA window (9001h-BFFFh) or is below the cell
; caches' limit (the generated load would drop the caches); d6 scratch
sp_seg:	cmp.w	smc_seg_limit,d7
	bcs.s	.bad
	move.w	d7,d6
	sub.w	#$9001,d6
	cmp.w	#$2fff,d6
	bcs.s	.bad
	andi.b	#$fe,ccr
	rts
.bad:	ori.b	#1,ccr
	rts

; d6.l = the base of segment d7.w (lower.putseg: TOP - 7FFFh - 16 seg)
sp_base:
	moveq	#0,d6
	move.w	d7,d6
	lsl.l	#4,d6
	neg.l	d6
	add.l	a6,d6
	sub.l	#$7fff,d6
	rts
