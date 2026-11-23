.setcpu "65C02"
.org $0A7F

; Replace the original DOS RWTS setup in S.UBS. The ProDOS reader uses
; the track, sector and destination page already supplied in $E0–$E3.
sector_read:
    lda #$AD
    sta $4E
    sta $BD5D
    lda $E3
    sta clear_tail+2
    lda #0
clear_tail:
    sta $FFFF               ; TRACK0 has a 16-bit EOF of $FFFF.

    lda $E0
    ora $E1
    bne normal_read

    ; Seeking to offset zero consumes the first block. Return early
    ; after opening the file, rewind the block index, then read.
    lda #$60                ; RTS
    sta $B7D5
    jsr $B7B5
    lda #$A9                ; Restore LDA #$01.
    sta $B7D5
    stz $F8
    jsr $B7D5
    bra finished

normal_read:
    jsr $B7B5
finished:
    lda #0
    sta $48
    bcs sector_read
    rts

.res $0AB5-*, $EA
