; Exodus saves use 64-byte character records. Keep roster edits and active
; party edits in their respective files, as Exodus does when forming a party.
RECORD = $1D00

edit_ultima2:
    lda #2
    sta editor_game
    lda #4
    sta slot_count
    stz record_index
    lda #<edit_u2_path
    sta edit_open+1
    lda #>edit_u2_path
    sta edit_open+2
    jmp editor_read

edit_ultima3_select:
    jsr choose_ultima3
    jcs extras
    sta PTR
    stx PTR+1
    lda (PTR)
    tay
@find_directory:
    lda (PTR),y
    cmp #'/'
    beq @save_directory
    dey
    bne @find_directory
    jmp extras
@save_directory:
    sty editor_directory
@copy_directory:
    lda (PTR),y
    sta editor_path,y
    dey
    bne @copy_directory

edit_ultima3:
    lda #3
    sta editor_game
    lda #<edit_files
    ldx #>edit_files
    jsr screen
@choose:
    jsr key
    cmp #$1B
    beq edit_ultima3_select
    cmp #'R'
    beq @roster
    cmp #'P'
    bne @choose
    lda #4
    sta slot_count
    ldx #12                 ; Second suffix in edit_save_names.
    bra @select
@roster:
    lda #20
    sta slot_count
    ldx #0
@select:
    ldy editor_directory
    lda #12
    sta editor_length
@copy_name:
    iny
    lda edit_save_names,x
    sta editor_path,y
    inx
    dec editor_length
    bne @copy_name
    sty editor_path
    lda #<editor_path
    sta edit_open+1
    lda #>editor_path
    sta edit_open+2
    lda slot_count
    cmp #4
    beq @party
    lda #<roster_slots
    ldx #>roster_slots
    bra @list
@party:
    lda #<party_slots
    ldx #>party_slots
@list:
    jsr screen
@read_slot:
    jsr key
    cmp #$1B
    beq edit_ultima3
    sec
    sbc #'A'
    cmp slot_count
    bcs @read_slot
    sta record_index
editor_read:
    jsr open_save
    jcs edit_io_error
    jsr set_record_mark
    bcs @read_error
    jsr MLI
    .byte $CA
    .word edit_read
    bcs @read_error
    lda edit_bytes
    cmp #64
    bne @read_error
    jsr close_save
    jcs edit_io_error
    lda RECORD
    and #$7F
    cmp #' '+1
    bcc @empty
    lda #<edit_header
    ldx #>edit_header
    jsr screen
    ldy #0
@name:
    lda RECORD,y
    and #$7F
    cmp #' '
    bcc @fields
    cmp #$7F
    bcs @fields
    jsr edit_char
    iny
    cpy #14
    bcc @name
@fields:
    lda editor_game
    cmp #2
    bne @u3_fields
    lda #<edit_u2_fields
    ldx #>edit_u2_fields
    bra @print_fields
@u3_fields:
    lda #<edit_u3_fields
    ldx #>edit_u3_fields
@print_fields:
    jsr print
    bra @field_key
@read_error:
    jsr close_save
    jmp edit_io_error
@empty:
    lda #<empty_slot
    ldx #>empty_slot
    jmp edit_message
@field_key:
    jsr key
    cmp #$1B
    jeq edit_back
    sec
    sbc #'1'
    tax
    lda editor_game
    cmp #2
    bne @u3_offset
    cpx #8
    bcs @field_key
    lda u2_offsets,x
    cpx #6
    bra @set_field
@u3_offset:
    cpx #6
    bcs @field_key
    lda u3_offsets,x
    cpx #4
@set_field:
    sta field_offset
    lda #1
    bcc :+
    inc
:
    sta field_size
    lda #<edit_current
    ldx #>edit_current
    jsr print
    ldy field_offset
    lda RECORD,y
    jsr print_bcd
    lda field_size
    cmp #2
    bne :+
    iny
    lda RECORD,y
    jsr print_bcd
:
    lda #<edit_input
    ldx #>edit_input
    jsr print
    stz edit_digit_count
    ldy #0
@digits:
    jsr key
    cmp #$1B
    jeq edit_back
    sec
    sbc #'0'
    cmp #10
    bcs @digits
    pha
    ora #'0'
    jsr edit_char
    pla
    bit edit_digit_count
    bvs @low_nibble
    asl
    asl
    asl
    asl
    sta edit_value,y
    lda #$40
    sta edit_digit_count
    bra @digits
@low_nibble:
    ora edit_value,y
    sta edit_value,y
    iny
    stz edit_digit_count
    cpy field_size
    bcc @digits
    lda #<edit_confirm
    ldx #>edit_confirm
    jsr print
@confirm:
    jsr key
    cmp #$1B
    jeq edit_back
    cmp #'S'
    bne @confirm
    jsr open_save
    bcs edit_io_error
    jsr get_record_mark
    lda edit_mark+2
    clc
    adc field_offset
    sta edit_mark+2
    jsr write_mark
    bcs @save_error
    lda field_size
    sta edit_write+4
    jsr MLI
    .byte $CB
    .word edit_write
    bcs @save_error
    lda write_count
    cmp field_size
    bne @save_error
    jsr close_save
    bcs edit_io_error
    lda #<edit_saved
    ldx #>edit_saved
    bra edit_message
@save_error:
    jsr close_save
edit_io_error:
    lda #<edit_error
    ldx #>edit_error
edit_message:
    jsr screen
    jsr key
edit_back:
    lda editor_game
    cmp #2
    jeq extras
    jmp edit_ultima3

print_bcd:
    pha
    lsr
    lsr
    lsr
    lsr
    jsr @digit
    pla
    and #$0F
@digit:
    cmp #10
    bcc :+
    lda #'?'-'0'
:
    clc
    adc #'0'
edit_char:
    ora #$80
    phy
    jsr COUT
    ply
    rts

open_save:
    jsr MLI
    .byte $C8
    .word edit_open
    bcs @failed
    lda edit_ref
    sta edit_read+1
    sta edit_write+1
    sta edit_mark+1
    sta edit_eof+1
    sta edit_close+1
    jsr MLI
    .byte $D1
    .word edit_eof
    bcs @mismatch
    lda slot_count
    lsr
    lsr                     ; 4 or 20 characters of 64 bytes.
    cmp edit_eof+3
    bne @mismatch
    lda edit_eof+2
    ora edit_eof+4
    bne @mismatch
    clc
    rts
@mismatch:
    jsr close_save
    sec
@failed:
    rts
close_save:
    jsr MLI
    .byte $CC
    .word edit_close
    rts
set_record_mark:
    jsr get_record_mark
write_mark:
    jsr MLI
    .byte $CE
    .word edit_mark
    rts
get_record_mark:
    lda record_index
    lsr
    lsr
    sta edit_mark+3
    lda record_index
    and #3
    clc
    ror
    ror
    ror
    sta edit_mark+2
    rts

editor_game: .byte 0
editor_directory: .byte 0
editor_length: .byte 0
editor_path: .res 40, 0
slot_count: .byte 0
record_index: .byte 0
field_offset: .byte 0
field_size: .byte 0
edit_digit_count: .byte 0
edit_value: .word 0
u2_offsets: .byte $15, $16, $17, $18, $19, $1A, $1D, $22
u3_offsets: .byte $12, $13, $14, $15, $20, $23
edit_open: .byte 3
    .word 0, IOBUF
edit_ref: .byte 0
edit_close: .byte 1, 0
edit_mark: .byte 2, 0, 0, 0, 0
edit_eof: .byte 2, 0, 0, 0, 0
edit_read: .byte 4, 0
    .word RECORD, 64
edit_bytes: .word 0
edit_write: .byte 4, 0
    .word edit_value, 0
write_count: .word 0

edit_u2_path: .byte .strlen("/U8/PLY/PLAYER"), "/U8/PLY/PLAYER"
edit_save_names: .byte "ULTIMA3/ROST", "ULTIMA3/PLRS"
edit_files: .byte 13, "  ULTIMA III PARTY EDITOR", 13, 13
    .byte "  P  Active party", 13, "  R  Character roster", 13, 13, "  Esc  Back", 0
roster_slots: .byte 13, "  CHARACTER ROSTER", 13, 13, "  Select a slot from A to T.", 13, 13, "  Esc  Back", 0
party_slots: .byte 13, "  ACTIVE PARTY", 13, 13, "  Select a member from A to D.", 13, 13, "  Esc  Back", 0
edit_header: .byte 13, "  Character  ", 0
edit_u2_fields: .byte 13, 13, "  1  Strength", 13, "  2  Agility", 13, "  3  Stamina", 13
    .byte "  4  Charisma", 13, "  5  Wisdom", 13, "  6  Intelligence", 13
    .byte "  7  Food", 13, "  8  Gold", 13, 13, "  Esc  Back", 0
edit_u3_fields: .byte 13, 13, "  1  Strength", 13, "  2  Dexterity", 13, "  3  Intelligence", 13
    .byte "  4  Wisdom", 13, "  5  Food", 13, "  6  Gold", 13, 13, "  Esc  Back", 0
edit_current: .byte 13, 13, "  Current  ", 0
edit_input: .byte 13, "  New      ", 0
edit_confirm: .byte 13, 13, "  S  Save       Esc  Cancel", 0
edit_saved: .byte 13, "  Saved. Press any key.", 0
empty_slot: .byte 13, "  Empty slot. Press any key.", 0
edit_error: .byte 13, "  Save file error. Press any key.", 0
