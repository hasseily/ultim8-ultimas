; Launcher code loads at $2000. Draw in the second HGR page.
HGR_PAGE = $4000
SCAN_PTR = $08
GLYPH_PTR = $0A
TEXT_LEFT = 3
TEXT_TOP = 53

setup_video:
    sta $C000               ; 80STORE off.
    sta $C002               ; Read and write main memory.
    sta $C004
    sta $C008               ; Main zero page and stack.
    sta $C00C               ; 40 columns, DHR off.
    sta $C00E
    bit $C05F
    rts

show_hgr:
    jsr setup_video
    bit $C055
    bit $C057
    bit $C052
    bit $C050
    rts

hgr_clear:
    stz SCAN_PTR
    lda #>HGR_PAGE
    sta SCAN_PTR+1
    lda #0
    tay
@clear:
    sta (SCAN_PTR),y
    iny
    bne @clear
    jsr music_poll
    inc SCAN_PTR+1
    ldx SCAN_PTR+1
    cpx #>(HGR_PAGE+$2000)
    bne @clear
    rts

; X is the scan line. Each byte contains seven pixels, low bit first.
hgr_line:
    lda scan_lo,x
    sta SCAN_PTR
    lda scan_hi,x
    sta SCAN_PTR+1
    rts

hgr_frame:
    jsr hgr_clear
    lda #<menu_header
    sta GLYPH_PTR
    lda #>menu_header
    sta GLYPH_PTR+1
    ldx #1
@row:
    jsr music_poll
    jsr hgr_line
    ldy #0
@read:
    lda (GLYPH_PTR)
    bmi @blank
    sta (SCAN_PTR),y
    iny
    bra @advance
@blank:
    and #$7F                ; Skip bytes cleared by hgr_clear.
@skip:
    iny
    dec a
    bne @skip
@advance:
    inc GLYPH_PTR
    bne :+
    inc GLYPH_PTR+1
:
    cpy #40
    bne @read
    inx
    cpx #43
    bne @row
    ldx #44
    jsr hgr_rule
    lda #TEXT_LEFT
    sta hgr_left
    sta hgr_col
    lda #TEXT_TOP
    sta hgr_y
    jmp show_hgr

hgr_rule:
    jsr hgr_line
    lda #$7F
    ldy #36
@pixel:
    sta (SCAN_PTR),y
    dey
    cpy #2
    bne @pixel
    rts

; A/X point to an ASCII string. CR advances the graphic text cursor.
screen:
    pha
    phx
    jsr hgr_frame
    plx
    pla
print:
    sta PTR
    stx PTR+1
    ldy #0
@char:
    jsr music_poll
    lda (PTR),y
    beq @done
    jsr hgr_char
    iny
    bne @char
    inc PTR+1
    bra @char
@done:
    rts

hgr_char:
    cmp #13
    beq @newline
    cmp #' '
    bcc @done
    cmp #127
    bcs @done
    phx
    phy
    ldx hgr_y
    cpx #185
    bcs @restore
    ldy hgr_col
    cpy #40
    bcs @restore
    sec
    sbc #' '
    stz GLYPH_PTR+1
    asl
    rol GLYPH_PTR+1
    asl
    rol GLYPH_PTR+1
    asl
    rol GLYPH_PTR+1
    clc
    adc #<menu_font
    sta GLYPH_PTR
    lda GLYPH_PTR+1
    adc #>menu_font
    sta GLYPH_PTR+1
    ldy #0
@row:
    jsr hgr_line
    lda (GLYPH_PTR),y
    phy
    ldy hgr_col
    sta (SCAN_PTR),y
    ply
    inx
    iny
    cpy #8
    bne @row
    inc hgr_col
@restore:
    ply
    plx
@done:
    rts
@newline:
    lda hgr_left
    sta hgr_col
    clc
    lda hgr_y
    adc #9
    sta hgr_y
    rts

hgr_left: .byte TEXT_LEFT
hgr_col:  .byte TEXT_LEFT
hgr_y:    .byte TEXT_TOP

.macro scan_table part
    .repeat 192, row
        .byte part (HGR_PAGE + (row & 7)*$400 + ((row >> 3) & 7)*$80 + (row >> 6)*40)
    .endrepeat
.endmacro
scan_lo: scan_table <
scan_hi: scan_table >
menu_font: .incbin "menu-font.bin"
menu_header: .incbin "menu-header.bin"
