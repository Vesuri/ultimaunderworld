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
; original's order through guest memory, but CS:[0F25h], stored once a record with the
; run's value (the graded run's SHR result replacing w0; nothing reads it between);
; offsets wrap at 16 bits as the generated code's.
; Native form (AGENTS.md, the native-code rule): a record is read into registers (the
; guest registers the last run left saved once a record, and put back where the record
; is not handled), the run's end checked by one add's carry, the 8.8 step from one long
; shift; the shade run indexes its table through a pointer set once a run (NOT of the
; byte, an offset that cannot wrap; the byte loop of the original's form where it can);
; the graded run takes the last ADD's carry once, from its result.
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
F_T1	equ	12			; the shade table's base
F_T2	equ	16			; the graded run's table's base - 8000h (a .l index of NOT)
F_REGS	equ	20			; d0-d3/d5: the registers the last run left
F_SEG1	equ	40
F_VSEG	equ	42
F_EMS	equ	44			; rt_ems_seg run
F_CF	equ	45			; the last run: 1 a shade run, else graded with its last carry
F_PUSH	equ	48			; SP - 2's word (PUSH DS; the next pushes 2 and 4 above)
F_SI0	equ	52			; SI at entry (sp_out: no record stored)
F_SIZE	equ	56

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
	move.l	a4,(F_SI0,sp)
	move.w	($7ffe-VIEW,a2),d7
	move.w	d7,(F_VSEG,sp)
	cmp.w	#$d001,d7
	scs	(F_EMS,sp)		; below D001h: no frame pages to expose
	bsr	sp_base
	add.l	#$7fff,d6
	move.l	d6,(F_VIEW,sp)		; the view buffer's byte 0 (+ 7FFFh)
	move.w	(-SP_SEG1-1,a0),d7
	move.w	d7,(F_SEG1,sp)
	bsr	sp_base
	move.l	d6,(F_T1,sp)
	move.w	(-SP_SEG2-1,a0),d7
	bsr	sp_base
	sub.l	#$8000,d6
	move.l	d6,(F_T2,sp)
	movea.w	d4,a0
	addq.w	#2,a0			; SP's index (SP xor 7FFFh) + 2
	lea	(-1,a2,a0.w),a0
	move.l	a0,(F_PUSH,sp)		; SP stays: the pushes' words fixed for the call

; ---- a record: read and checked into registers, no guest state changed ----
; The common path falls through: a graded run (most records) with no taken branch to it;
; the rare cases (SI's last records, the first store's exposure, the shade run) branch.
; d6's high word stays 0 from here to the run (the row read, DI and the divide's dividend).
sp_rec:	movem.l	d0-d3/d5,(F_REGS,sp)	; the last run's registers (sp_out puts them back)
	ifd	UW_SYNC
	cmpa.l	(F_SI0,sp),a4
	bne	sp_out			; one record a call: the head, to poll
	endif
	move.w	a4,d7			; SI
	move.l	#$7ffe,d6
	sub.w	d7,d6			; w0's index in DS
	cmp.w	#$fff6,d7
	bhi	sp_si_end		; w1-w4 (or w0) past DS's end
	move.w	(a3,d6.w),d0		; w0
	bmi	sp_term
	move.w	(-2,a3,d6.w),d1		; w1
	move.w	(-4,a3,d6.w),d2		; w2
	move.w	(-6,a3,d6.w),d3		; w3
	move.w	(-8,a3,d6.w),d5		; w4
	cmp.w	d2,d1
	ble.s	.count			; w2 >= w1 (signed): no swap
	exg	d1,d2			; the start x w2, the end w1
	exg	d3,d5			; s0 w4, s1 w3
.count:	move.w	d2,d7
	sub.w	d1,d7			; |w2 - w1|
	cmp.w	#$7ffe,d7
	bhi	sp_out			; a count of 8000h or more
	addq.w	#1,d7			; the count
	sub.w	d3,d5			; s1 - s0
	move.w	#$7ffe-ROWS,d6
	sub.w	d0,d6
	sub.w	d0,d6			; the index of SS:[2 w0 + 95Eh]
	move.w	(a2,d6.w),d6		; SS:[2 w0 + 95Eh]
	add.w	d1,d6			; DI
	add.w	d7,d6			; DI + the count: past 10000h a carry with a remainder
	bcc.s	.in
	bne	sp_out			; the run past DS's end
.in:	sub.w	d7,d6			; DI
	tst.w	d5
	beq.s	.commit
	movea.l	d6,a1			; DI
	move.w	d5,d6
	bpl.s	.pos
	neg.w	d6
	bmi.s	.min			; s1 - s0 8000h
.pos:	divu.w	d7,d6			; the quotient, the remainder above
	movea.w	d6,a0			; q1
	clr.w	d6
	divu.w	d7,d6			; the remainder's fraction (it is below the count)
	swap	d6
	move.w	a0,d6
	swap	d6			; q1:fraction
	lsr.l	#8,d6			; BH q1, BL the fraction's high byte
	tst.w	d5
	bpl.s	.step
	neg.w	d6			; a falling shade
	bra.s	.step
.min:	move.l	#$8000,d6
	divu.w	d7,d6
	swap	d6
	tst.w	d6
	bne	sp_out			; the DIV's remainder negative: a divide error
	swap	d6
	neg.w	d6			; IDIV's quotient of -8000h
	lsl.w	#8,d6			; BL 0
	neg.w	d6
.step:	swap	d7
	move.w	d6,d7
	swap	d7			; the step (BX) above the count
	move.l	a1,d6			; DI

; ---- the commit: from here the record is the original's ----
; d0 w0, d1 the start x, d2 the end x (BP), d3 s0, d5 s1 - s0, d6 DI, d7 the count (the
; graded run's step above it). CS:[0F25h] is the run's own: w0 (the shade run), w0 shr 1
; (the graded run, its SHR's store replacing the record's).
.commit:
	move.w	d3,($7ffe-S0,a2)	; s0
	move.w	d1,($7ffe-X0,a2)	; the start x
	movea.l	(F_PUSH,sp),a1
	move.w	G_DS(a6),(a1)		; PUSH DS
	tst.b	(F_EMS,sp)
	beq	sp_expose
sp_exposed:
	lea	(10,a4),a4		; SI past the record
	movea.w	d6,a5			; DI
	movea.l	(F_VIEW,sp),a0
	suba.l	d6,a0			; the view buffer's byte DI
	tst.w	d5
	beq	sp_shade

; the graded run (+0193D); a0 the view buffer, a1 the pushes
	move.w	a4,(2,a1)		; PUSH SI
	move.w	G_ES(a6),(4,a1)		; PUSH ES
	move.l	d7,d5
	swap	d5			; the step (BX)
	add.w	d5,d5			; SHL BP,1
	lsl.w	#8,d3
	move.b	#$80,d3			; BH s0, BL 80h
	move.w	d3,d6
	sub.w	#$40,d3			; BX - 40h
	add.w	#$40,d6			; CX + 40h
	movea.l	(F_CS,sp),a1
	btst	#0,d0			; SHR CS:[0F25h],1: CF w0's bit 0
	beq.s	.keep
	exg	d3,d6			; XCHG BX,CX
.keep:	lsr.w	#1,d0
	move.w	d0,(-SP_F25-1,a1)
	move.w	d6,d1			; CX
	move.w	d3,d2			; DX = BX
	move.w	d7,d0			; AX the count
	add.w	d7,a5			; DI + count (its low word)
	movea.l	(F_T2,sp),a1
	move.l	a4,d6			; SI after the record (its low word)
	movea.w	#SHADES,a4		; SI 696Eh
	moveq	#0,d7
.even:	move.w	d2,d3			; BH = DH
	move.b	(a0),d3			; BL = DS:[DI]
	move.w	d3,d7
	add.w	a4,d7			; BX + SI
	not.w	d7
	move.b	(a1,d7.l),(a0)		; DS:[DI] = ES:[BX + SI]
	subq.l	#1,a0			; DI + 1
	add.w	d5,d2			; DX += BP
	subq.w	#1,d0
	beq.s	.dx
	move.w	d1,d3			; BH = CH
	move.b	(a0),d3
	move.w	d3,d7
	add.w	a4,d7
	not.w	d7
	move.b	(a1,d7.l),(a0)
	subq.l	#1,a0
	add.w	d5,d1			; CX += BP
	subq.w	#1,d0
	bne.s	.even
	cmp.w	d5,d1			; the last ADD's carry: its sum below BP
	bra.s	.cf
.dx:	cmp.w	d5,d2
.cf:	scs	(F_CF,sp)
	move.b	(1,a0),d7		; the last byte stored
	lsl.w	#8,d7
	move.b	d3,d7
	move.w	d7,d3			; BX: BH it, BL the byte read
	eori.w	#$7fff,d5		; BP
	movea.l	d6,a4			; POP SI
	bra	sp_rec

; the shade run (+01856): PUSH ES, DH = s0, each byte through the table in place; a0 the
; view buffer, a1 the pushes
sp_shade:
	move.w	G_ES(a6),(2,a1)		; PUSH ES (below DS's)
	movea.l	(F_CS,sp),a1
	move.w	d0,(-SP_F25-1,a1)	; CS:[0F25h] = w0
	move.w	d2,d5
	eori.w	#$7fff,d5		; BP the end x
	move.w	d3,d2
	lsl.w	#8,d2			; DH s0 (DL each byte read)
	move.w	d7,d1			; CX the count
	add.w	d7,a5			; DI + count (its low word)
	move.w	d2,d6
	add.w	#SHADES,d6		; the table's offset for DL 0
	cmp.w	#$ff00,d6
	bhi.s	.wrap			; DL's would wrap: the original's byte loop
	movea.l	(F_T1,sp),a1
	adda.l	#$7fff-$ff,a1
	suba.l	d6,a1			; the byte b's entry at a1 + (NOT b)
	moveq	#0,d7
	subq.w	#1,d1			; the bytes - 1 (DBF)
.run:	move.b	(a0),d7			; DL = DS:[DI]
	not.b	d7
	move.b	(a1,d7.w),(a0)		; DS:[DI] = ES:[BX + 696Eh]
	subq.l	#1,a0			; DI + 1
	dbf	d1,.run
	clr.w	d1
	not.b	d7
	move.b	d7,d2			; DL the last byte read
	move.b	(1,a0),d6		; BH the last byte stored
	bra.s	.bx
.wrap:	movea.l	(F_T1,sp),a1
.run2:	move.b	(a0),d2			; DL = DS:[DI]
	move.w	d2,d7
	add.w	#SHADES,d7
	eori.w	#$7fff,d7
	move.b	(a1,d7.w),d6		; BH = ES:[BX + 696Eh]
	move.b	d6,(a0)			; DS:[DI] = BH
	subq.l	#1,a0			; DI + 1
	subq.w	#1,d1
	bne.s	.run2
.bx:	lsl.w	#8,d6
	move.b	d2,d6
	move.w	d6,d3			; BX: BH the last byte stored, BL the last read
	move.w	(F_SEG1,sp),d0	; AX the table's segment
	move.b	#1,(F_CF,sp)		; the last run a shade run
	bra	sp_rec

; SI at FFF7h or above: the terminator where w0 fits, else not handled
sp_si_end:
	cmp.w	#$fffe,d7
	bhi	sp_out			; w0 past DS's end
	move.w	(a3,d6.w),d0		; w0
	bmi	sp_term
	bra	sp_out			; w1-w4 past DS's end

; the first store with the view buffer at D001h or above: its frame pages exposed
sp_expose:
	st	(F_EMS,sp)
	move.w	G_DS(a6),-(sp)
	move.w	(F_VSEG+2,sp),G_DS(a6)
	jsr	rt_ems_seg		; the view buffer's frame pages, as its load copies them in
	move.w	(sp)+,G_DS(a6)
	bra	sp_exposed

; the last record: CS:[0F25h] = w0, AX = w0 shl 1, SI + 2, the RET
sp_term:
	movea.l	(F_CS,sp),a0
	move.w	d0,(-SP_F25-1,a0)
	asl.w	#1,d0			; SHL AX,1
	move.w	ccr,G_FL(a6)
	move.b	d0,G_PF(a6)
	addq.l	#2,a4
	movea.l	(F_ES,sp),a1
	lea	(F_SIZE,sp),sp
	moveq	#1,d7
	rts

; a record not handled: declined at the first, else the loop head with the last run's
; flags; the registers the last run left
sp_out:	movem.l	(F_REGS,sp),d0-d3/d5
	cmpa.l	(F_SI0,sp),a4
	beq.s	.none			; no record stored
	cmp.b	#1,(F_CF,sp)
	bne.s	.grad
	move.w	a5,d7
	subq.w	#1,d7			; DI before the last INC DI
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
