; Adapted from Slicks'n'Slide src/platform/amiga/pc_sampler.s at 406e212 (manifest/references.tsv).
	section	.text,code
	xdef	amiga_pc_sample
	xref	amiga_pc_window
	xref	amiga_pc_window_end
	xref	amiga_frames
	xref	amiga_pc_samples
	xref	amiga_pc_sample_count
	xref	amiga_pc_sample_capacity
	xref	amiga_pc_sample_missed
	xref	amiga_pc_sample_period
	xref	amiga_pc_sample_latch
	xref	amiga_pc_sample_timer

; Diagnostic PC sample (argument PCPROF, amiga_platform.c), called from the
; DSP block timer's CIA-B interrupt (sb_timer, level 6) while that timer runs
; continuously for the sampler; d0/d1/a0/a1 are scratch. Each call reloads
; the running timer's latch with a jittered period (amiga_pc_sample_latch) so
; samples cannot phase-lock to the display beam, then finds the level-6
; exception frame (SR.w, PC.l, format/vector $0078) on the supervisor stack.
; Samples are 8 bytes: pc.l, window index.w, stack offset.b, SR high byte.b,
; only inside a window (amiga_pc_window below $ffff, until amiga_frames
; reaches amiga_pc_window_end).
amiga_pc_sample:
	movem.l	d2-d3,-(sp)
	move.l	amiga_pc_sample_period,d0	; xorshift32 jitter
	move.l	d0,d1
	lsl.l	#7,d1
	eor.l	d1,d0
	move.l	d0,d1
	lsr.l	#8,d1
	lsr.l	#1,d1
	eor.l	d1,d0
	move.l	d0,d1
	lsl.l	#8,d1
	eor.l	d1,d0
	move.l	d0,amiga_pc_sample_period
	andi.l	#511,d0
	addi.w	#900,d0			; 900..1411 E-clock ticks
	move.l	d0,amiga_pc_sample_latch
	movea.l	amiga_pc_sample_timer,a0	; low latch; high is +$100
	move.b	d0,(a0)
	lsr.w	#8,d0
	move.b	d0,$100(a0)
	moveq	#0,d1
	move.w	amiga_pc_window,d1
	cmpi.w	#$ffff,d1
	beq.s	.done
	move.l	amiga_frames,d0
	cmp.l	amiga_pc_window_end,d0
	bcs.s	.open
	move.w	#$ffff,amiga_pc_window	; the window's fields are over
	bra.s	.done
.open:
	lea	12(sp),a0			; above saved d2/d3 and return
	move.w	#191,d2			; sb_timer and the CIA resource's dispatch are below
.scan:
	cmpi.w	#$0078,6(a0)
	beq.s	.candidate
.next:
	addq.l	#2,a0
	dbf	d2,.scan
	addq.l	#1,amiga_pc_sample_missed
	bra.s	.done
.candidate:
	move.b	(a0),d3			; SR high byte: user or supervisor, no trace
	andi.b	#$d8,d3
	bne.s	.next
	btst	#0,5(a0)		; even PC
	bne.s	.next
	move.l	amiga_pc_sample_count,d0
	cmp.l	amiga_pc_sample_capacity,d0
	bcc.s	.done
	movea.l	amiga_pc_samples,a1
	lea	(a1,d0.l*8),a1
	addq.l	#1,d0
	move.l	d0,amiga_pc_sample_count
	move.l	2(a0),(a1)+
	move.w	d1,(a1)+
	move.l	a0,d0
	sub.l	sp,d0
	move.b	d0,(a1)+
	move.b	(a0),(a1)
.done:
	movem.l	(sp)+,d2-d3
	rts
