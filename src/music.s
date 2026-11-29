.setcpu "65C02"

MLI = $BF00
IOBUF = $B900                   ; The Brooks palette ends here.
SONG = $BD00                    ; One 512-byte packet block below ProDOS.
MB = $0E

.segment "CODE"
    jmp music_start             ; $0C00
    jmp music_poll              ; $0C03
    jmp music_stop              ; $0C06
    jmp music_select            ; $0C09: A/X = Pascal path, Y = Phasor flag.

music_start:
    lda music_state
    bne @done
    lda #<stones_path
    ldx #>stones_path
    ldy #0
    bra music_select
@done:
    rts

music_select:
    sta music_path
    stx music_path+1
    sty requested_native
    jsr music_stop              ; Close the previous song before opening another.
    jsr find_mockingboard
    bcc @found
    lda requested_native
    beq @no_card
    lda #3                      ; This arrangement requires a native Phasor.
    rts
@no_card:
    lda #1
    rts
@found:
    jsr load_song
    bcc @loaded
    lda #2
    rts
@loaded:
    jsr music_external_rom
    lda music_card
    sta MB+1
    stz MB
    ldx #$80
    lda #7
    ldy requested_native
    beq @setup
    jsr phasor_native
    lda #$10                    ; Native VIA-A at $Cn10, VIA-B at $Cn80.
    sta MB
    ldx #$70
    lda #$1F                    ; Both active-low chip selects are outputs.
@setup:
    stx right_offset+1
    pha
    ldy #3
    lda #$FF
    sta (MB),y
    ldy #$83
    sta (MB),y
    pla
    ldy #2
    sta (MB),y
    ldy #$82
    sta (MB),y
    ldy #0
    tya                         ; Reset all PSGs. In native mode $Cn90
    sta (MB),y
    ldy #$80                    ; addresses both VIAs for identical writes.
    sta (MB),y
    lda #4
    sta (MB),y
    ldy #0
    sta (MB),y
    ldy #14
    lda #$40
    sta (MB),y                 ; Poll Timer 1 without routing its IRQ.
    ldy #11
    lda (MB),y
    sta music_acr
    ora #$40                   ; Free-running Timer 1.
    sta (MB),y
    lda #1
    sta music_state
    jsr music_byte
    bne @invalid               ; First packet must start immediately.
    jsr music_packet
    lda music_state
    beq @file_error
    lda #0
    rts
@invalid:
    jsr music_stop
@file_error:
    lda #2
    rts

music_poll:
    php
    pha
    lda music_state
    cmp #1
    bne @done
    phy
    ldy #13
    lda (MB),y
    and #$40
    beq @restore_y
    ldy #4
    lda (MB),y                 ; Acknowledge the elapsed tick.
    dec music_wait
    bne @restore_y
    phx
    jsr music_packet
    plx
@restore_y:
    ply
@done:
    pla
    plp
    rts

music_stop:
    lda music_state
    cmp #1
    bne @done
    stz music_state
    ldy #0                      ; Reset all voices before restoring card mode.
    lda #0
    sta (MB),y
    ldy #$80
    sta (MB),y
    lda #4
    sta (MB),y
    ldy #0
    sta (MB),y
    ldy #11
    lda music_acr
    sta (MB),y
    ldy #13
    lda #$40
    sta (MB),y
    lda MB
    beq :+
    jsr phasor_compat
:
    jsr music_restore_rom
    jmp close_song
@done:
    rts

; A packet contains a tick delay, a write count, and register/value pairs.
; The count's high bit introduces a new little-endian timer period.
music_packet:
    jsr music_byte
    pha
    and #$7F
    sta music_count
    pla
    bpl @write
    jsr music_byte
    ldy #4
    sta (MB),y
    jsr music_byte
    iny
    sta (MB),y
@write:
    lda music_count
    beq @schedule
    jsr music_byte
    cmp #$40
    bcs @abort
    tax
    jsr music_byte
    jsr music_write
    dec music_count
    bra @write
@schedule:
    jsr music_byte
    cmp #$FE
    bne @end_marker
    jsr read_song
    bcs @abort
    jsr music_byte
@end_marker:
    cmp #$FF
    bne @wait
    jsr MLI
    .byte $CE                   ; Rewind to the first block.
    .word music_mark
    bcs @abort
    jsr read_song
    bcs @abort
    jsr music_byte
    bne @abort
    lda #1                     ; Begin the next pass on the next tick.
@wait:
    beq @abort
    sta music_wait
    rts
@abort:
    jmp music_stop

music_byte:
    lda music_fetch+2
    cmp #>(SONG + $200)
    bcc music_fetch
    lda #$FF
    rts
music_fetch:
    lda SONG
    inc music_fetch+1
    bne @done
    inc music_fetch+2
@done:
    cmp #0                     ; Return Z for the byte, even at a page boundary.
    rts

; Bit 4 routes to the right VIA, bit 5 to its secondary PSG.
music_write:
    pha
    txa
    and #$20
    beq @primary
    lda #$14                    ; Phasor secondary selected, bus idle.
    bra @select
@primary:
    lda #$0C                    ; Mockingboard ignores the chip-select bits.
@select:
    sta ay_idle
    ldy #0
    txa
    and #$10
    beq :+
right_offset:
    ldy #$80
:
    iny
    txa
    and #$0F
    sta (MB),y
    dey
    lda ay_idle
    ora #3
    sta (MB),y                 ; Latch register address.
    lda ay_idle
    sta (MB),y
    iny
    pla
    sta (MB),y
    dey
    lda ay_idle
    ora #2
    sta (MB),y                 ; Write register data.
    lda ay_idle
    sta (MB),y
    rts

; A stereo Mockingboard exposes two consecutive-read 6522 counters at
; $Cn04 and $Cn84. Probe with reads only, including when a slot is empty.
find_mockingboard:
    jsr music_external_rom
    stz MB
    ldx #0
@slot:
    lda music_slots,x
    beq @absent
    sta MB+1
    phx
    ldy #4
    jsr music_counter
    bcs @next
    ldy #$84
    jsr music_counter
    bcs @next
    lda requested_native
    beq @next                   ; Carry is clear from music_counter.
    jsr probe_phasor
@next:
    plx
    bcc @found
    inx
    bra @slot
@found:
    lda MB+1
    sta music_card
@absent:
    jmp music_restore_rom       ; Both paths preserve the probe's carry.

; Touch the mode switch only after detecting two VIAs in this slot.
; In native mode a store to $Cn96 writes the T1 latch on BOTH VIAs.
; On a Mockingboard it writes at most VIA-B. Restore both latch bytes.
probe_phasor:
    jsr phasor_native
    ldy #$86
    lda (MB),y
    pha
    ldy #$16
    lda (MB),y
    pha
    eor #$FF
    ldy #$96
    sta (MB),y
    ldy #$16
    cmp (MB),y
    beq :+
    sec
    bra @restore
:
    clc
@restore:
    pla
    sta (MB),y
    pla
    ldy #$86
    sta (MB),y
    jmp phasor_compat

phasor_native:
    lda MB+1
    asl
    asl
    asl
    asl
    tax
    lda $C08D,x                 ; Clear the latch and select mode 5.
    rts
phasor_compat:
    ; X still holds the slot offset after probe_phasor, but a song may
    ; have changed it by the time music_stop restores mode 0.
    php
    lda MB+1
    asl
    asl
    asl
    asl
    tax
    lda $C088,x
    plp
    rts

music_counter:
    ldx #6
@read:
    sec
    lda (MB),y
    nop
    nop
    sbc (MB),y
    cmp #2
    bcc @absent
    cmp #14
    bcs @absent
    dex
    bne @read
    clc
    rts
@absent:
    sec
    rts

music_external_rom:
    lda $C015
    sta music_intcx
    sta $C006
    lda $C017
    sta music_slot3
    sta $C00B
    rts
music_restore_rom:
    lda music_slot3
    bmi :+
    sta $C00A
:
    lda music_intcx
    bpl :+
    sta $C007
:
    rts

load_song:
    jsr MLI
    .byte $C8
    .word music_open
    bcs @done
    lda music_ref
    sta music_read_ref
    sta music_mark_ref
    sta music_close_ref
    jsr read_song
    bcc @done
    jsr close_song
    sec
@done:
    rts

read_song:
    jsr MLI
    .byte $CA
    .word music_read
    bcs @done
    lda music_actual
    bne @short
    lda music_actual+1
    cmp #2
    bne @short
    stz music_fetch+1
    lda #>SONG
    sta music_fetch+2
    clc
@done:
    rts
@short:
    sec
    rts

close_song:
    jsr MLI
    .byte $CC
    .word music_close
    rts

music_slots: .byte $C4, $C5, $C1, $C2, $C3, $C6, $C7, 0
music_state: .byte 0
music_card: .byte 0
music_acr: .byte 0
music_intcx: .byte 0
music_slot3: .byte 0
music_wait: .byte 0
music_count: .byte 0
requested_native: .byte 0
ay_idle: .byte 0
stones_path: .byte 17, "/U8/JUKEBOX/U5.05"
music_open: .byte 3
music_path: .word stones_path
    .word IOBUF
music_ref: .byte 0
music_read: .byte 4
music_read_ref: .byte 0
    .word SONG, 512
music_actual: .word 0
music_mark: .byte 2
music_mark_ref: .byte 0
    .res 3, 0
music_close: .byte 1
music_close_ref: .byte 0
