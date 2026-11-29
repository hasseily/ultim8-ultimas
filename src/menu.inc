; Menu pages carry a heading, row table, row count and starting scan line.
; Each row contains a shortcut, a height in scan lines, and a label pointer.
ROW_STEP = 14
TALL_ROW = 20
MENU_MAX_ROWS = 8
MENU_ROWS = $0C

choose_menu:
    sta PTR
    stx PTR+1
    sty menu_selection
    ldy #0
@page:
    lda (PTR),y
    sta menu_heading,y
    iny
    cpy #6
    bne @page
    lda menu_items
    sta MENU_ROWS
    lda menu_items+1
    sta MENU_ROWS+1
    jsr hgr_frame
    lda menu_heading
    ldx menu_heading+1
    jsr print
    lda menu_first_row
    sta menu_next_row
    stz menu_index
@row:
    jsr draw_menu_item
    inc menu_index
    lda menu_index
    cmp menu_count
    bcc @row
    ldx #173
    jsr hgr_rule
    lda #181
    sta hgr_y
    lda menu_heading
    cmp #<blank_heading
    bne @sub_footer
    lda menu_heading+1
    cmp #>blank_heading
    bne @sub_footer
    lda #3
    sta hgr_col
    lda #<main_controls
    ldx #>main_controls
    jsr print
    lda #31
    sta hgr_col
    lda #<main_version
    ldx #>main_version
    bra @controls
@sub_footer:
    lda #1
    sta hgr_col
    lda #<sub_controls
    ldx #>sub_controls
@controls:
    jsr print
    lda menu_selection
    jsr mark_menu_item
@key:
    jsr key
    cmp #13
    beq @return
    cmp #$1B
    beq @cancel
    cmp #$0B               ; Up or Left.
    beq @up
    cmp #$08
    beq @up
    cmp #$0A               ; Down or Right.
    beq @down
    cmp #$15
    beq @down
    sta menu_key
    stz menu_index
@find:
    lda menu_index
    jsr menu_item_offset
    lda (MENU_ROWS),y
    cmp menu_key
    beq @found
    inc menu_index
    lda menu_index
    cmp menu_count
    bcc @find
    bra @key
@found:
    ldx menu_index
    rts
@up:
    lda menu_selection
    beq @key
    dec
    bra @update
@down:
    lda menu_selection
    inc
    cmp menu_count
    bcs @key
@update:
    pha
    lda menu_selection
    jsr mark_menu_item
    pla
    sta menu_selection
    jsr mark_menu_item
    bra @key
@return:
    lda menu_selection
    jsr menu_item_offset
    lda (MENU_ROWS),y
@cancel:
    ldx menu_selection
    rts

menu_item_offset:
    asl
    asl
    tay
    rts

draw_menu_item:
    ldx menu_index
    lda menu_next_row
    sta menu_line,x
    sta hgr_y
    lda #4
    sta hgr_col
    lda menu_index
    jsr menu_item_offset
    lda (MENU_ROWS),y
    jsr hgr_char
    lda #7
    sta hgr_col
    sta hgr_left
    iny
    lda (MENU_ROWS),y
    clc
    adc menu_next_row
    sta menu_next_row
    iny
    lda (MENU_ROWS),y
    pha
    iny
    lda (MENU_ROWS),y
    tax
    pla
    jsr print
    lda #TEXT_LEFT
    sta hgr_left
    rts

mark_menu_item:
    tax
    jsr menu_item_offset
    iny
    lda (MENU_ROWS),y
    cmp #ROW_STEP
    bne :+
    lda #12
:
    sta mark_rows
    lda menu_line,x
    tax
    dex
    dex
@row:
    jsr music_poll
    jsr hgr_line
    ldy #36
@pixel:
    lda (SCAN_PTR),y
    eor #$7F
    sta (SCAN_PTR),y
    dey
    cpy #2
    bne @pixel
    inx
    dec mark_rows
    bne @row
    rts

main_selection: .byte 0
menu_selection: .byte 0
menu_index: .byte 0
menu_key: .byte 0
mark_rows: .byte 0
menu_next_row: .byte 0
menu_line: .res MENU_MAX_ROWS, 0
menu_heading: .word 0
menu_items: .word 0
menu_count: .byte 0
menu_first_row: .byte 0

main_controls: .asciiz "Arrows Move   Return Select"
main_version: .asciiz "v1.0.2"
sub_controls: .asciiz "Arrows Move   Return Select   Esc Back"
blank_heading: .byte 0
heading1: .byte "Ultima I:", 13, "The First Age of Darkness", 0
heading2: .byte "Ultima II:", 13, "Revenge of the Enchantress", 0
heading3: .asciiz "Ultima III"
heading5: .asciiz "Ultima V (12-Apr-1988)"
heading_extras: .asciiz "Extras"
heading_editors: .asciiz "Party Editors"
heading_music: .asciiz "Ultima Music"
heading_import: .asciiz "Import Saved Games"

.macro menu label, heading, items, count, first_row
    .assert count <= MENU_MAX_ROWS, error, "Too many menu rows"
label:
    .word heading, items
    .byte count, first_row
.endmacro

menu main_menu, blank_heading, main_items, 8, 53
menu menu1, heading1, items1, 2, 76
menu menu2, heading2, items2, 3, 76
menu menu3, heading3, items3, 5, 76
menu menu5, heading5, items5, 1, 76
menu extras_menu, heading_extras, extras_items, 3, 76

.macro item shortcut, label, height
    .byte shortcut
    .ifblank height
        .byte ROW_STEP
    .else
        .byte height
    .endif
    .word label
.endmacro

main_items:
    item '0', name0
    item '1', heading1, TALL_ROW
    item '2', heading2, TALL_ROW
    item '3', name3
    item '4', name4
    item '5', name5
    item 'X', heading_extras
    item 'C', name_credits
items1:
    item '1', name1_original
    item '2', name1_beginning
items2:
    item '1', name2_revision
    item '2', name2_trilogy
    item '3', name2_dhgr
items3:
    item '1', name3_exodus
    item '2', name3_egypt
    item '3', name3_pirate
    item '4', name3_slavelords
    item '5', name3_spaceship
items5:
    item '1', name5_edition
extras_items:
    item 'P', heading_editors
    item 'M', heading_music
    item 'I', heading_import

name0: .asciiz "Akalabeth"
name3: .asciiz "Ultima III: Exodus"
name4: .asciiz "Ultima IV: Quest of the Avatar"
name5: .asciiz "Ultima V: Warriors of Destiny"
name_credits: .asciiz "Credits"
name1_original: .asciiz "Original (1981)"
name1_beginning: .asciiz "The Beginning (1986)"
name2_revision: .asciiz "Revision 3 (1982)"
name2_trilogy: .asciiz "Trilogy (1989)"
name2_dhgr: .asciiz "Beastie DHGR"
name3_exodus: .asciiz "Exodus"
name3_egypt: .asciiz "Ultimore: Egypt"
name3_pirate: .asciiz "Ultimore: Pirate World"
name3_slavelords: .asciiz "Ultimore: Slavelords"
name3_spaceship: .asciiz "Ultimore: Spaceship Crash"
name5_edition: .asciiz "Warriors of Destiny"

credits_text:
    .byte "Credits", 13, 13
    .byte "Richard Garriott and Origin Systems", 13, "  Ultima games", 13
    .byte "4AM", 13, "  Disk preservation", 13
    .byte "qkumba", 13, "  ProDOS ports", 13
    .byte "Alex Lee", 13, "  8-bit Games collection", 13
    .byte "Beastie", 13, "  Ultima II DHGR edition", 13
    .byte "Rikkles", 13, "  U8U Collection", 13
    .byte "Press any key to return.", 0
