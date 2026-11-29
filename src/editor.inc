; The editor loads on demand in MAIN $6000. Read one complete save in
; $9000-$ADFF and write only the selected field back through the MLI.
SAVE_DATA = $9000
record = $10
character_name = $12
value_ptr = $14
array_start = $16
variable = $18
descriptor = $1A

editor_entry:
    ldy #0
@game:
    lda #<editors_menu
    ldx #>editors_menu
    jsr choose_menu
    cmp #$1B
    beq editor_done
    phx
    jsr editor_game
    ply
    bra @game
editor_game:
    sta edit_game
editor_edition:
    lda edit_game
    cmp #'3'
    beq @ultima3
    bcs @later
    cmp #'1'
    bne @ultima2
    lda #<editor_menu1
    ldx #>editor_menu1
    jsr editor_choose
    beq editor_done
    txa
    bra editor_open_set
@ultima2:
    lda #<editor_menu2
    ldx #>editor_menu2
    jsr editor_choose
    beq editor_done
    txa
    clc
    adc #((ultima2_sets-save_sets)/8)
    bra editor_open_set
@ultima3:
    lda #<editor_menu3
    ldx #>editor_menu3
    jsr editor_choose
    beq editor_done
    txa
    asl
    clc
    adc #((ultima3_sets-save_sets)/8)
    sta scenario_set
    lda #<u3_edit_types
    ldx #>u3_edit_types
    jsr editor_choose
    beq editor_edition
    txa
    clc
    adc scenario_set
    bra editor_open_set
@later:
    cmp #'4'
    beq :+
    lda #((ultima5_set-save_sets)/8)
    bra editor_open_set
:
    lda #((ultima4_set-save_sets)/8)
    bra editor_open_set
editor_done:
    rts

editor_choose:
    ldy #0
    jsr choose_menu
    cmp #$1B
    rts

editor_open_set:
    asl
    asl
    asl
    tax
    lda save_sets,x
    sta save_path
    lda save_sets+1,x
    sta save_path+1
    ldy #0
@copy:
    lda save_sets+2,x
    sta expected_size,y
    inx
    iny
    cpy #6
    bne @copy
    lda edit_game
    sec
    sbc #'1'
    asl
    tax
    lda game_fields,x
    sta field_table
    lda game_fields+1,x
    sta field_table+1
editor_read_set:
    jsr open_save
    jcs editor_read_error
    stz io_buffer
    lda #>SAVE_DATA
    sta io_buffer+1
    lda expected_size
    sta io_size
    lda expected_size+1
    sta io_size+1
    jsr read_save
    php
    jsr close_save
    bcs @close_error
    plp
    jcs editor_read_error
    stz member
    lda edit_game
    cmp #'1'
    bne :+
    lda slot_stride
    jne editor_member
    jsr locate_basic_character
    jcs editor_empty
    lda #<u1_basic_fields
    ldx #>u1_basic_fields
    jmp editor_character_fields
:
    lda slot_total
    cmp #1
    bne editor_members
    jmp editor_member
@close_error:
    plp
    jmp editor_read_error

editor_members:
    lda #<pick_member
    ldx #>pick_member
    jsr screen
    stz member
@slot:
    jsr find_member
    lda member
    cmp #10
    ldy #3
    bcc :+
    ldy #21
    sbc #10
:
    sty hgr_col
    tax
    lda slot_rows,x
    sta hgr_y
    lda member
    clc
    adc #'A'
    jsr hgr_char
    lda #' '
    jsr hgr_char
    jsr print_member
    inc member
    lda member
    cmp slot_total
    bcc @slot
    lda #165
    sta hgr_y
    lda #3
    sta hgr_col
    lda edit_game
    cmp #'4'
    bcc @no_supplies
    lda #<pick_supplies
    ldx #>pick_supplies
    jsr print
@no_supplies:
    lda #<escape_line
    ldx #>escape_line
    jsr print
@key:
    jsr key
    cmp #$1B
    jeq editor_back
    cmp #'S'
    bne @letter
    lda edit_game
    cmp #'4'
    bcs editor_supplies
    ; S is a roster slot in Exodus.
    lda #'S'
@letter:
    sec
    sbc #'A'
    cmp slot_total
    bcs @key
    sta member
editor_member:
    jsr find_member
    jsr member_exists
    bcc editor_empty
    lda field_table
    ldx field_table+1
editor_character_fields:
    sta fields
    stx fields+1
    jmp editor_fields

editor_supplies:
    lda #$FF
    sta member
    lda #>(SAVE_DATA+$100)
    sta record+1
    stz record
    ldx #<u4_supplies
    ldy #>u4_supplies
    lda edit_game
    cmp #'4'
    beq :+
    lda #$80                 ; U5 party resources begin at file offset $180.
    sta record
    ldx #<u5_supplies
    ldy #>u5_supplies
:
    stx fields
    sty fields+1
    jmp editor_fields

editor_read_error:
    lda #<read_problem
    ldx #>read_problem
    jsr editor_notice
    bra editor_back
editor_empty:
    lda #<empty_member
    ldx #>empty_member
    jsr editor_notice
    lda slot_total
    cmp #1
    jne editor_members
editor_back:
    lda edit_game
    cmp #'4'
    jcc editor_edition
    rts

editor_notice:
    jsr screen
    jmp key

; U5 stores 16 eight-byte names followed by 16 sixteen-byte stat blocks.
; Other fixed-format saves place the name inside each character record.
find_member:
    stz record
    lda #>SAVE_DATA
    sta record+1
    ldx member
    beq @name
@offset:
    lda record
    clc
    adc slot_stride
    sta record
    bcc :+
    inc record+1
:
    dex
    bne @offset
@name:
    lda edit_game
    cmp #'5'
    beq @u5
    lda record
    clc
    adc name_offset
    sta character_name
    lda record+1
    adc #0
    sta character_name+1
    rts
@u5:
    lda member
    asl
    asl
    asl
    sta character_name
    lda #>SAVE_DATA
    sta character_name+1
    lda record
    clc
    adc #$80
    sta record
    bcc :+
    inc record+1
:
    rts

member_exists:
    lda (character_name)
    and #$7F
    cmp #' '+1
    bcc @empty
    cmp #$7F
    bcs @empty
    sec
    rts
@empty:
    clc
    rts

print_member:
    jsr member_exists
    bcs @name
    lda #'-'
    jsr hgr_char
    lda #'-'
    jmp hgr_char
@name:
    ldy #0
@letter:
    lda (character_name),y
    and #$7F
    cmp #' '
    bcc @done
    cmp #$7F
    bcs @done
    jsr hgr_char
    iny
    cpy name_length
    bcc @letter
@done:
    rts

editor_fields:
    lda #<character_header
    ldx #>character_header
    ldy member
    cpy #$FF
    bne :+
    lda #<supplies_header
    ldx #>supplies_header
:
    jsr screen
    lda member
    cmp #$FF
    beq :+
    jsr print_member
:
    lda #13
    jsr hgr_char
    stz selected
    lda fields
    ldx fields+1
    sta descriptor
    stx descriptor+1
@field:
    ldy #1
    lda (descriptor),y
    beq @footer
    ldx selected
    lda field_keys,x
    jsr hgr_char
    lda #' '
    jsr hgr_char
    jsr field_label
    lda #26
    sta hgr_col
    jsr resolve_value
    jsr show_number
    lda #13
    jsr hgr_char
    inc selected
    jsr next_field
    bra @field
@footer:
    lda #<escape_line
    ldx #>escape_line
    jsr print
@key:
    jsr key
    cmp #$1B
    jeq editor_field_back
    ldx selected
@match:
    dex
    bmi @key
    cmp field_keys,x
    bne @match
    stx selected
    lda fields
    sta descriptor
    lda fields+1
    sta descriptor+1
    cpx #0
    beq editor_prompt
:
    jsr next_field
    dex
    bne :-
    bra editor_prompt

editor_field_back:
    lda slot_total
    cmp #1
    jeq editor_back
    jmp editor_members

field_label:
    ldy #0
    lda (descriptor),y
    pha
    iny
    lda (descriptor),y
    tax
    pla
    jmp print
next_field:
    lda descriptor
    clc
    adc #7
    sta descriptor
    bcc :+
    inc descriptor+1
:
    rts

; Each field carries its offset, native encoding and a maximum input.
resolve_value:
    ldy #3
    lda (descriptor),y
    sta encoding
    ldy #2
    lda (descriptor),y
    cmp #$FF                 ; The original Ultima I stores FOOD separately.
    beq @basic_food
    clc
    adc record
    sta value_ptr
    lda record+1
    adc #0
    sta value_ptr+1
    bra @length
@basic_food:
    lda basic_food
    sta value_ptr
    lda basic_food+1
    sta value_ptr+1
@length:
    ldx encoding
    lda encoding_bytes,x
    sta field_bytes
    rts

editor_prompt:
    lda #<value_header
    ldx #>value_header
    jsr screen
    jsr field_label
    lda #<current_label
    ldx #>current_label
    jsr print
    jsr resolve_value
    jsr show_number
    lda #<limit_label
    ldx #>limit_label
    jsr print
    ldy #4
    ldx #0
@limit:
    lda (descriptor),y
    sta number,x
    iny
    inx
    cpx #3
    bcc @limit
    jsr emit_number
    lda #<input_label
    ldx #>input_label
    jsr print
    jsr zero_number
    stz digit_count
@digit:
    jsr key
    cmp #$1B
    jeq editor_fields
    cmp #13
    beq @entered
    sec
    sbc #'0'
    cmp #10
    bcs @digit
    ldx digit_count
    cpx #5
    jcs @range
    inc digit_count
    pha
    ora #'0'
    jsr hgr_char
    pla
    jsr append_digit
    bra @digit
@entered:
    lda digit_count
    beq @digit
    ldy #6
    ldx #2
@within:
    lda number,x
    cmp (descriptor),y
    bcc @confirm
    bne @range
    dey
    dex
    bpl @within
@confirm:
    jsr encode_value
    lda #<confirm_label
    ldx #>confirm_label
    jsr print
@confirm_key:
    jsr key
    cmp #$1B
    jeq editor_fields
    cmp #'S'
    bne @confirm_key
    jsr write_field
    bcs @failed
    lda #<saved_label
    ldx #>saved_label
    jsr editor_notice
    jmp editor_fields
@failed:
    lda #<write_problem
    ldx #>write_problem
    jsr editor_notice
    jmp editor_read_set
@range:
    lda #<range_problem
    ldx #>range_problem
    jsr editor_notice
    jmp editor_prompt

open_save:
    jsr MLI
    .byte $C8
    .word save_open
    bcs @done
    lda save_ref
    sta save_close+1
    sta save_eof+1
    sta save_mark+1
    sta save_io+1
    jsr MLI
    .byte $D1
    .word save_eof
    bcs @wrong
    lda actual_size+2
    bne @wrong
    lda actual_size+1
    cmp expected_size+1
    bne @wrong
    lda actual_size
    cmp expected_size
    bne @wrong
    clc
@done:
    rts
@wrong:
    jsr close_save
    sec
    rts
close_save:
    jsr MLI
    .byte $CC
    .word save_close
    rts
read_save:
    jsr MLI
    .byte $CA
    .word save_io
    bra check_io
write_save:
    jsr MLI
    .byte $CB
    .word save_io
check_io:
    bcs @done
    lda io_count
    cmp io_size
    bne @short
    lda io_count+1
    cmp io_size+1
    bne @short
    clc
@done:
    rts
@short:
    sec
    rts
seek_save:
    jsr MLI
    .byte $CE
    .word save_mark
    rts

write_field:
    jsr resolve_value
    lda value_ptr
    sta field_address
    sta field_mark
    lda value_ptr+1
    sta field_address+1
    sec
    sbc #>SAVE_DATA
    sta field_mark+1
    jsr open_save
    bcs @done
    jsr seek_save
    bcs @fail
    lda #<old_field
    sta io_buffer
    lda #>old_field
    sta io_buffer+1
    lda field_bytes
    sta io_size
    stz io_size+1
    jsr read_save
    bcs @fail
    lda field_address
    sta value_ptr
    lda field_address+1
    sta value_ptr+1
    ldy field_bytes
@compare:
    dey
    lda old_field,y
    cmp (value_ptr),y
    bne @fail
    tya
    bne @compare
    jsr seek_save
    bcs @fail
    lda #<new_field
    sta io_buffer
    lda #>new_field
    sta io_buffer+1
    jsr write_save
    bcs @fail
    jsr close_save
    bcs @done
    lda field_address
    sta value_ptr
    lda field_address+1
    sta value_ptr+1
    ldy field_bytes
@update:
    dey
    lda new_field,y
    sta (value_ptr),y
    tya
    bne @update
    clc
@done:
    rts
@fail:
    jsr close_save
    sec
    rts

save_open: .byte 3
save_path: .word 0
    .word IOBUF
save_ref: .byte 0
save_close: .byte 1, 0
save_eof: .byte 2, 0
actual_size: .res 3, 0
save_mark: .byte 2, 0
field_mark: .word 0
    .byte 0
save_io: .byte 4, 0
io_buffer: .word 0
io_size: .word 0
io_count: .word 0

; These six bytes follow the pointer in each save_sets entry.
expected_size: .word 0
slot_total: .byte 0
slot_stride: .byte 0
name_offset: .byte 0
name_length: .byte 0

edit_game: .byte 0
scenario_set: .byte 0
member: .byte 0
field_table: .word 0
fields: .word 0
selected: .byte 0
field_bytes: .byte 0
field_address: .word 0
old_field: .res 5, 0
new_field: .res 5, 0
digit_count: .byte 0

pick_member: .asciiz "Party Editor - Select a character"
pick_supplies: .byte "S  Party supplies", 13, 0
character_header: .asciiz "Party Editor - "
supplies_header: .asciiz "Party Editor - Party supplies"
value_header: .byte "Party Editor - Edit attribute", 13, 13, 0
slot_rows: .byte 70, 79, 88, 97, 106, 115, 124, 133, 142, 151
field_keys: .byte "123456789ABC"
escape_line: .asciiz "Esc  Back"
current_label: .byte 13, 13, "Current  ", 0
limit_label: .byte 13, "Range    0 - ", 0
input_label: .byte 13, 13, "Return  Accept    Esc  Cancel", 13, 13, "New      ", 0
confirm_label: .byte 13, 13, "S  Save       Esc  Cancel", 0
saved_label: .asciiz "Saved. Press any key."
empty_member: .byte "No character in this slot.", 13, "Create and save one in the game.", 13, "Press any key.", 0
read_problem: .byte "Save missing or invalid.", 13, "Press any key.", 0
write_problem: .byte "Save could not be written.", 13, "Press any key.", 0
range_problem: .byte "Value is out of range.", 13, "Press any key.", 0

menu editors_menu, heading_editors, editor_games, 5, 76
editor_games:
    item '1', heading1, TALL_ROW
    item '2', heading2, TALL_ROW
    item '3', name3
    item '4', name4
    item '5', name5

editor_heading1: .asciiz "Ultima I Party Editor"
editor_heading2: .asciiz "Ultima II Party Editor"
editor_heading3: .asciiz "Ultima III Party Editor"
menu editor_menu1, editor_heading1, items1, 2, 76
menu editor_menu2, editor_heading2, items2, 3, 76
menu editor_menu3, editor_heading3, items3, 5, 76

.include "editor_formats.inc"
