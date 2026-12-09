; Native compute row (annotations/hle.csv kind compute, resume continue; the contract of
; docs/native-compute.md, tools/compute_oracle.py), on the generated state-block equates;
; the form of src/runtime/compute_shade_pass.s.
; Owner authorization 2026-12-07 (docs/open-work.md, speed item 7): natives of the three
; hottest translated routines.
;
; rt_hle_edge_walk: UW.EXE+06A59 (a target of the renderer's CALL BP at +06424, and the
; fall-through after +06A56's clipper call), the shaded polygon's edge walk, to its CALL of
; the shading pass at +06C01 (the continuation). CX vertices at DS:415Ch, three words each
; (x, y, shade); the scanline records at DS:5690h, five words each (y, x min, x max, the
; shade at the min, at the max), record r of row ymin + r:
;   vertex 0 copied after the last (MOVSW to ES:DI); [567Eh] = CX;
;   each vertex's y below 0 set to 0, then ymax = max(-1000, y) with the last vertex at it
;   giving x and shade, ymin = min(1000, y); [566Eh] = ymax, [566Ch] = ymin;
;   record ymax: ymax, x, x, shade, shade; the x min and max words of rows ymax - 1 down to
;   ymin - 1 set to 1000 and -1000;
;   each edge (vertex i to i + 1; PUSH SI, the next vertex, POP SI after): [5670h] = x1,
;   [5684h] = s1;
;   y0 = y1: record y0's y word; the smaller x with its shade where it is at most x min,
;   the larger where it is at least x max; AX/BX the larger's x and shade, CX/DX the
;   smaller's, BP s0 - s1;
;   otherwise from the vertex with the larger y (xs, ys, ss; CX = s0 when it is vertex i):
;   [5670h] = xs, [5684h] = ss, [5674h] = ys; the x and shade steps by IDIV as 16.16
;   ([5678h]:[5676h], [567Ch]:[567Ah]: the quotient, then twice the remainder's 8000h
;   fraction); the fractions from 8000h ([5672h], [5682h]); PUSH CX; rows ys - 1 down to
;   ye, each: its y word, both sums stepped first, x (and the shade) stored where x is
;   below x min, and where above x max ([5680h] counts the rows to 0); BX ye - 1, AX:BP
;   the x sum, DX the x step's high word; POP CX;
;   then [567Eh] counts the edges to 0; the top bit of record ymax + 1's y word set (OR,
;   its flags); SI 5690h; PUSH DI (record ymax + 1).
; The words below SP are the original's: PUSH DI's, and below it the last sloped edge's
; PUSH CX. Each value is computed
; at its natural width: the sums as longs, a record by one pointer in reversed guest
; memory (word o at TOP - o - 1: a record's words at p, p - 2, ... p - 8, the next row
; down at p + 10).
; Resume (d7): 1 the CALL at +06C01, every flag as the OR leaves it.
; Declined (d7 = 0) before any write: TF or DF set; ES or SS not DS; DS in the VGA window,
; below the cell caches' limit or at D001h or above (the EMS frame); CX 0 or above 64;
; vertex 0's y below 0 (its copy, the last edge's end, is not clamped); ymax - ymin above
; 4000 (the records past DS's end); SP below 4 or the two pushed words meeting the
; vertices, the variables or the records. No divide can fault: |y1 - y0| is 1 to 7FFFh
; and the second dividend's remainder is below the divisor.
;
; ABI (docs/native-compute.md): d0-d3 AX CX DX BX, d4/d5 SP/BP xor 7FFFh,
; a4/a5 SI/DI, a1/a2/a3 ES/SS/DS bases, a6 TOP (guest byte L at TOP - L);
; d6.l = CS at entry; d6, d7, a0 scratch.

	include	"equates.i"

	xdef	rt_hle_edge_walk
	xref	smc_seg_limit

	section	.text,code

VERTS	equ	$415c			; DS: the vertices
RECS	equ	$5690			; DS: the scanline records
V_YMIN	equ	$566c
V_YMAX	equ	$566e
V_XS	equ	$5670
V_XF	equ	$5672
V_YS	equ	$5674
V_XSTEP	equ	$5676			; a long: [5678h]:[5676h]
V_SSTEP	equ	$567a			; a long: [567Ch]:[567Ah]
V_EDGES	equ	$567e
V_ROWS	equ	$5680
V_SF	equ	$5682
V_SS	equ	$5684
MAXN	equ	64			; vertices
MAXH	equ	4000			; ymax - ymin
YMIN0	equ	1000
YMAX0	equ	-1000

; a word of DS at offset o: (W-o,a3); a long at o (its high word at o + 2): (L-o,a3)
W	equ	$7ffe
L	equ	$7ffc

F_SP	equ	0			; d4 at entry
F_CX	equ	2			; the guest CX so far
F_AX	equ	4			; the last edge's AX, BX, DX, BP (BP as the guest's)
F_BX	equ	6
F_DX	equ	8
F_BP	equ	10
F_N	equ	12			; the edges left
F_YMIN	equ	14
F_SIZE	equ	16

rt_hle_edge_walk:
	tst.b	G_TF(a6)
	bne	ew_no
	tst.b	G_DF(a6)
	bne	ew_no
	move.w	G_DS(a6),d7
	cmp.w	G_ES(a6),d7
	bne	ew_no
	cmp.w	G_SS(a6),d7
	bne	ew_no
	cmp.w	smc_seg_limit,d7
	bcs	ew_no			; below the cell caches' limit
	cmp.w	#$d001,d7
	bcc	ew_no			; the EMS frame
	sub.w	#$9001,d7
	cmp.w	#$2fff,d7
	bcs	ew_no			; DS's 64 KiB meet A0000h-BFFFFh
	move.w	d1,d6
	beq	ew_no
	cmp.w	#MAXN,d6
	bhi	ew_no
	lea	(W-VERTS,a3),a0		; vertex 0's x
	tst.w	(-2,a0)
	bmi	ew_no			; vertex 0's y below 0
; the y extent, read only: d6 the vertices - 1, d7 y, a0 the vertex; AX and BP kept
	move.l	d0,-(sp)
	move.l	d5,-(sp)
	subq.w	#1,d6
	move.w	#YMIN0,d0		; ymin
	move.w	#YMAX0,d5		; ymax
.scan:	move.w	(-2,a0),d7
	bpl.s	.pos
	moveq	#0,d7			; clamped
.pos:	cmp.w	d5,d7
	blt.s	.low
	move.w	d7,d5
.low:	cmp.w	d0,d7
	bgt.s	.next
	move.w	d7,d0
.next:	subq.l	#6,a0
	dbf	d6,.scan
	move.w	d5,d6
	sub.w	d0,d6			; ymax - ymin (at least 0)
	cmp.w	#MAXH,d6
	bhi	ew_out
	mulu.w	#10,d6
	add.l	#RECS+12,d6		; past record ymax + 1's terminator byte
; the pushed words [SP - 4, SP) against the vertices [415Ch, 415Ch + 6 CX + 6), the
; variables and the records [566Ch, d6)
	moveq	#0,d7
	move.w	d4,d7
	eori.w	#$7fff,d7		; SP
	cmp.w	#4,d7
	bcs	ew_out
	cmp.w	#VERTS,d7
	bls.s	.stack			; below the vertices
	subq.w	#4,d7
	cmp.l	d6,d7
	bcc.s	.stack			; SP - 4 at or past the records
	cmp.w	#V_YMIN-4,d7
	bhi	ew_out			; meets the variables or the records
	move.w	d1,d6
	mulu.w	#6,d6
	add.w	#VERTS+6,d6
	cmp.w	d6,d7
	bcs	ew_out			; meets the vertices
.stack:	addq.l	#8,sp			; AX and BP (the commit sets both)

; ---- the commit: from here the routine is the original's ----
	lea	(-F_SIZE,sp),sp
	move.w	d4,(F_SP,sp)
	move.w	d1,(F_N,sp)
	move.w	d0,(F_YMIN,sp)
	lea	(W-VERTS,a3),a4		; vertex 0
	move.w	d1,d7
	mulu.w	#6,d7
	movea.l	a4,a0
	suba.l	d7,a0			; vertex CX
	move.l	(-2,a4),(-2,a0)		; MOVSW, MOVSW: x and y
	move.w	(-4,a4),(-4,a0)		; MOVSW: the shade
; the clamps, the extent again with the top vertex's x (d2) and shade (d3)
	move.w	d1,d6
	subq.w	#1,d6
	movea.l	a4,a0
	move.w	#YMIN0,d0
	move.w	#YMAX0,d5
.clamp:	move.w	(-2,a0),d7
	bpl.s	.cpos
	clr.w	(-2,a0)			; MOV [SI],0
	moveq	#0,d7
.cpos:	cmp.w	d5,d7
	blt.s	.clow
	move.w	d7,d5
	move.w	(a0),d2			; BP: its x
	move.w	(-4,a0),d3		; DI: its shade
.clow:	cmp.w	d0,d7
	bgt.s	.cnext
	move.w	d7,d0
.cnext:	subq.l	#6,a0
	dbf	d6,.clamp
	move.w	d5,(W-V_YMAX,a3)
	move.w	d0,(W-V_YMIN,a3)
; record ymax, then the x min and max words of rows ymax - 1 down to ymin - 1
	move.w	d5,d6
	sub.w	d0,d6			; ymax - ymin
	move.w	d6,d7
	mulu.w	#10,d7
	lea	(W-RECS,a3),a0
	suba.l	d7,a0			; record ymax
	move.w	d5,(a0)
	move.w	d2,(-2,a0)
	move.w	d2,(-4,a0)
	move.w	d3,(-6,a0)
	move.w	d3,(-8,a0)
	movea.l	a0,a5			; record ymax, kept for the end
	move.l	#$fc1803e8,d7		; x max -1000 (the long's high word), x min 1000
.init:	lea	(10,a0),a0
	move.l	d7,(-4,a0)		; x min 1000, x max -1000
	dbf	d6,.init
	; CX is 0 after the LOOP, but no state at the continuation shows it: a closed
	; polygon with a sloped edge has one that runs down, which sets CX before the last
	; sloped edge's PUSH CX and before the end, and a flat edge sets CX itself

; ---- the edges: a4 vertex i ----
ew_edge:
	move.w	(-6,a4),d0		; x1
	move.w	(-10,a4),d1		; s1
	move.w	d0,(W-V_XS,a3)
	move.w	d1,(W-V_SS,a3)
	; PUSH SI's word is the one the end's PUSH DI replaces
	move.w	(-2,a4),d5		; y0
	move.w	(-8,a4),d6		; y1
	cmp.w	d6,d5
	beq	ew_flat
	bgt.s	.down			; y0 > y1: from vertex i
	; from vertex i + 1: xs x1, ss s1, ys y1; the deltas to vertex i
	move.w	(a4),d2
	sub.w	d0,d2			; x0 - x1
	move.w	(-4,a4),d3
	sub.w	d1,d3			; s0 - s1
	exg	d5,d6			; d5 ys, d6 ye
	bra.s	.steps
.down:	move.w	(a4),d0			; xs x0
	move.w	(-4,a4),d1		; ss s0
	move.w	d0,(W-V_XS,a3)
	move.w	d1,(W-V_SS,a3)
	move.w	d1,(F_CX,sp)		; MOV CX,[SI-2]
	move.w	(-6,a4),d2
	sub.w	d0,d2			; x1 - x0
	move.w	(-10,a4),d3
	sub.w	d1,d3			; s1 - s0
.steps:	move.w	d5,(W-V_YS,a3)
	sub.w	d5,d6
	neg.w	d6			; dy = ys - ye, 1 to 7FFFh
	move.w	d2,d7
	bsr	ew_step
	move.l	d7,(L-V_XSTEP,a3)
	move.l	d7,d2			; the x step
	move.w	d3,d7
	bsr	ew_step
	move.l	d7,(L-V_SSTEP,a3)
	move.l	d7,d3			; the shade step
	move.w	#$8000,(W-V_XF,a3)
	move.w	#$8000,(W-V_SF,a3)
	clr.w	(W-V_ROWS,a3)		; the rows counted to 0
	move.w	(F_SP,sp),d7
	movea.w	d7,a0
	move.w	(F_CX,sp),(3,a2,a0.w)	; PUSH CX
	swap	d0
	move.w	#$8000,d0		; the x sum xs:8000h
	swap	d1
	move.w	#$8000,d1		; the shade sum ss:8000h
	; record ys - 1
	move.w	d5,d7
	sub.w	(F_YMIN,sp),d7
	mulu.w	#10,d7
	lea	(W-RECS+10,a3),a0
	suba.l	d7,a0
	subq.w	#1,d5			; the row ys - 1
	subq.w	#1,d6			; the rows - 1 (DBF)
.row:	move.w	d5,(a0)			; its y
	subq.w	#1,d5
	add.l	d2,d0
	add.l	d3,d1
	move.l	d0,d7
	swap	d7			; x
	cmp.w	(-2,a0),d7
	bge.s	.max
	move.w	d7,(-2,a0)
	move.l	d1,d4
	swap	d4
	move.w	d4,(-6,a0)		; the shade at the min
.max:	cmp.w	(-4,a0),d7
	ble.s	.nrow
	move.w	d7,(-4,a0)
	move.l	d1,d4
	swap	d4
	move.w	d4,(-8,a0)		; the shade at the max
.nrow:	lea	(10,a0),a0
	dbf	d6,.row
	move.w	d5,(F_BX,sp)		; BX ye - 1
	move.w	d0,(F_BP,sp)		; BP the x sum's low word
	swap	d0
	move.w	d0,(F_AX,sp)		; AX its high word
	swap	d2
	move.w	d2,(F_DX,sp)		; DX the x step's high word
	bra.s	ew_pop

; y0 = y1: d0 x1, d1 s1, d5 y0
ew_flat:
	move.w	(-4,a4),d3		; s0
	move.w	d3,d7
	sub.w	d1,d7
	move.w	d7,(F_BP,sp)		; BP s0 - s1
	move.w	d5,d7
	sub.w	(F_YMIN,sp),d7
	mulu.w	#10,d7
	lea	(W-RECS,a3),a0
	suba.l	d7,a0			; record y0
	move.w	d5,(a0)
	move.w	(a4),d2			; x0
	; (d2, d3) vertex i's x and shade, (d0, d1) vertex i + 1's: the smaller x first
	cmp.w	d0,d2
	ble.s	.ord
	exg	d0,d2
	exg	d1,d3
.ord:	cmp.w	(-2,a0),d2
	bgt.s	.fmax
	move.w	d2,(-2,a0)
	move.w	d3,(-6,a0)
.fmax:	cmp.w	(-4,a0),d0
	blt.s	.fregs
	move.w	d0,(-4,a0)
	move.w	d1,(-8,a0)
.fregs:	move.w	d0,(F_AX,sp)		; AX the larger x, BX its shade
	move.w	d1,(F_BX,sp)
	move.w	d2,(F_CX,sp)		; CX the smaller, DX its shade
	move.w	d3,(F_DX,sp)

ew_pop:	subq.l	#6,a4			; POP SI: the next vertex
	subq.w	#1,(F_N,sp)
	bne	ew_edge

; ---- the end: [567Eh] 0, record ymax + 1's terminator, SI, PUSH DI ----
	clr.w	(W-V_EDGES,a3)
	lea	(-10,a5),a0		; record ymax + 1 (its y word's high byte at a0)
	move.b	(a0),d6
	or.b	#$80,d6
	move.w	ccr,G_FL(a6)
	move.b	d6,G_PF(a6)
	move.b	d6,(a0)
	move.l	a3,d7
	sub.l	a0,d7
	add.w	#W,d7			; DI: record ymax + 1's offset
	movea.w	d7,a5
	movea.w	#RECS,a4		; SI
	move.w	(F_SP,sp),d4
	addq.w	#2,d4
	move.w	a5,(-1,a2,d4.w)		; PUSH DI
	move.w	(F_AX,sp),d0
	move.w	(F_CX,sp),d1
	move.w	(F_DX,sp),d2
	move.w	(F_BX,sp),d3
	move.w	(F_BP,sp),d5
	eori.w	#$7fff,d5
	lea	(F_SIZE,sp),sp
	moveq	#1,d7
	rts

ew_out:	move.l	(sp)+,d5
	move.l	(sp)+,d0
ew_no:	moveq	#0,d7
	rts

; d7.l = the 16.16 step of the delta d7.w over d6.w rows (IDIV, then IDIV of the
; remainder's 8000h fraction, doubled; the quotient, then the fraction, cannot overflow);
; d4 scratch
ew_step:
	ext.l	d7
	divs.w	d6,d7			; remainder:quotient
	move.w	d7,d4
	swap	d4
	clr.w	d4			; the quotient << 16
	clr.w	d7
	asr.l	#1,d7			; the remainder << 15
	divs.w	d6,d7
	ext.l	d7
	add.l	d7,d7			; twice the fraction
	add.l	d4,d7
	rts
