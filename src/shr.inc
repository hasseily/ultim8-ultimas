; Use the IIgs ROM check, the VidHD slot signature or Appletini's
; SmartPort controller ID before touching the IIgs video registers.
splash:
    jsr detect_shr
    bcs :+
    rts
:
    lda #$01
    sta old_video
    stz old_shadow
    lda is_gs
    beq @open
    lda $C029
    sta old_video
    lda $C035
    sta old_shadow
@open:
    jsr MLI
    .byte $C8
    .word shr_open
    bcs @done
    lda shr_ref
    sta shr_read_ref
    sta shr_close_ref
    lda #$41               ; Linear addressing with SHR hidden.
    sta $C029
    stz $C035
    stz $C035              ; Balance the speaker alias on a //e.
    lda #$20
    sta @store+2
@page:
    jsr MLI
    .byte $CA
    .word shr_read
    bcs @restore
    lda shr_actual+1
    cmp #1
    bne @restore
    lda shr_actual
    bne @restore
    ldx #0
    sta $C005              ; Writes to aux; instructions still in main.
@byte:
    lda SHRPAGE,x
@store:
    sta $2000,x
    inx
    bne @byte
    sta $C004
    inc @store+2
    lda @store+2
    cmp #$A0
    bne @page
    lda #$C1
    sta $C029
    jsr key
@restore:
    lda old_video
    sta $C029
    lda old_shadow
    sta $C035
    sta $C035
    jsr MLI
    .byte $CC
    .word shr_close
@done:
    rts

detect_shr:
    stz is_gs
    lda $FBB3
    cmp #$06
    bne @no
    jsr $FE1F
    bcs @cards
    inc is_gs
    sec
    rts
@cards:
    sta $C00B              ; Expose slot 3's external ROM for the scan.
    ldx #$C7
@slot:
    stx @signature+2
    stx @verify+2
    ldy #2
@byte:
@signature:
    lda $C700,y
    cmp vidhd_id,y
    bne @next
@verify:
    cmp $C700,y
    bne @next
    dey
    bpl @byte
    sta $C00A
    sec
    rts
@next:
    dex
    cpx #$C0
    bne @slot
    sta $C00A
    ; SmartPort STATUS/GETDIB on controller unit 0 in slot 7.
    lda $C705
    cmp #3
    bne @no
    lda $C707
    bne @no
    lda $C7FF
    clc
    adc #3
    bcs @no
    sta @smartport+1
@smartport:
    jsr $C700
    .byte 0
    .word appletini_args
    bcs @no
    lda SHRPAGE+8
    cmp #9
    bcc @no
    ldy #8
@compare:
    lda SHRPAGE+9,y
    cmp appletini_id,y
    bne @no
    dey
    bpl @compare
    sec
    rts
@no:
    clc
    rts

vidhd_id: .byte $24, $EA, $4C
appletini_id: .byte "Appletini"
appletini_args:
    .byte 3, 0
    .word SHRPAGE
    .byte 3
is_gs: .byte 0
old_video: .byte 0
old_shadow: .byte 0
shr_path: .byte 13, "/U8/TITLE.SHR"
shr_open:
    .byte 3
    .word shr_path, IOBUF
shr_ref: .byte 0
shr_read:
    .byte 4
shr_read_ref: .byte 0
    .word SHRPAGE, $0100
shr_actual: .word 0
shr_close:
    .byte 1
shr_close_ref: .byte 0
