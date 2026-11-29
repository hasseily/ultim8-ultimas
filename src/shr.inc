; Use the IIgs ROM check, the VidHD slot signature or Appletini's
; SmartPort controller ID before touching the IIgs video registers.
splash:
    jsr detect_shr
    bcc @hgr
    lda has_brooks
    beq @shr
    jsr show_brooks
    bcc @done
@shr:
    jsr show_shr
    bcc @done
@hgr:
    lda #<hgr_path
    ldx #>hgr_path
    jsr splash_open
    bcs @done
    lda #0
    ldx #$40
    ldy #$60
    jsr splash_load
    php
    jsr splash_close
    plp
    bcs @done
    jmp splash_key
@done:
    rts

show_shr:
    lda #<shr_path
    ldx #>shr_path
    jsr splash_open
    bcs @done
    lda #$01
    sta old_video
    lda is_gs
    beq @load
    lda $C029
    sta old_video
    lda $C035
    sta old_shadow
    stz $C035
@load:
    lda #$41               ; Linear addressing with SHR hidden.
    sta $C029
    lda #1
    ldx #$20
    ldy #$A0
    jsr splash_load
    php
    jsr splash_close
    plp
    bcs @restore
    lda #$C1
    sta $C029
    jsr splash_key
    clc
@restore:
    lda old_video
    sta $C029
    lda is_gs
    beq @done
    lda old_shadow
    sta $C035
@done:
    rts

; A/X point to the Pascal path. The same read buffer works in all modes.
splash_open:
    sta splash_path
    stx splash_path+1
    jsr MLI
    .byte $C8
    .word shr_open
    bcs @done
    lda shr_ref
    sta shr_read_ref
    sta shr_close_ref
@done:
    rts

; A selects MAIN (0) or AUX (1). X and Y are the start and end page.
; Read with MAIN selected, then use CPU stores to reach Appletini's mirror.
splash_load:
    stx @store+2
    sty @end+1
    sta @bank+1
@page:
    jsr MLI
    .byte $CA
    .word shr_read
    bcs @bad
    lda shr_actual+1
    cmp #1
    bne @bad
    lda shr_actual
    bne @bad
    php
    sei                    ; An IRQ must see MAIN writes.
@bank:
    lda #0
    beq :+
    sta $C005
:
    ldx #0
@byte:
    lda SHRPAGE,x
@store:
    sta $2000,x
    inx
    bne @byte
    sta $C004
    plp
    inc @store+2
    lda @store+2
@end:
    cmp #0
    bne @page
    clc
    rts
@bad:
    sec
    rts

splash_close:
    jsr MLI
    .byte $CC
    .word shr_close
    rts

load_music_player:
    jsr mute_music_calls
    lda #<music_player_path
    ldx #>music_player_path
    jsr splash_open
    bcs @done
    lda shr_ref
    sta music_player_ref
    jsr MLI
    .byte $CA
    .word music_player_read
    php
    jsr splash_close
    plp
    bcs mute_music_calls
    lda music_player_actual
    cmp #<MUSIC_PLAYER_BYTES
    bne mute_music_calls
    lda music_player_actual+1
    cmp #>MUSIC_PLAYER_BYTES
    bne mute_music_calls
@done:
    rts
mute_music_calls:
    lda #$60                    ; Safe entries if MENU.MUSIC cannot load.
    sta music_start
    sta music_poll
    sta music_stop
    sta music_select+2
    lda #$A9                    ; LDA #2 / RTS: song unavailable.
    sta music_select
    lda #2
    sta music_select+1
    rts
music_player_path: .byte 14, "/U8/MENU.MUSIC"
music_player_read: .byte 4
music_player_ref: .byte 0
    .word music_start, MUSIC_PLAYER_BYTES
music_player_actual: .word 0

splash_key:
    jsr music_start
@wait:
    jsr music_poll
    bit KBD
    bpl @wait
    bit KBDSTRB
    rts

detect_shr:
    stz is_gs
    stz has_brooks
    lda $FBB3
    cmp #$06
    bne @no
    jsr $FE1F
    bcs @cards
    inc is_gs
    sec
    rts
@cards:
    jsr detect_lintxt
    bcc :+
    rts
:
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
hgr_path: .byte 13, "/U8/TITLE.HGR"
shr_path: .byte 13, "/U8/TITLE.SHR"
shr_open:
    .byte 3
splash_path:
    .word 0, IOBUF
shr_ref: .byte 0
shr_read:
    .byte 4
shr_read_ref: .byte 0
    .word SHRPAGE, $0100
shr_actual: .word 0
shr_close:
    .byte 1
shr_close_ref: .byte 0

.include "brooks.inc"
