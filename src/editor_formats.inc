; Decimal entry is shared across the native binary, packed BCD and Applesoft
; formats. The values are nonnegative. Each field defines the game's limit.
BCD_BYTE = 0
BCD_BE = 1
BCD_LE = 2
BINARY_LE = 3
BASIC_FLOAT = 4
encoding_bytes: .byte 1, 2, 2, 2, 5
encoding: .byte 0
number: .res 3, 0
doubled: .res 3, 0
digits: .res 5, 0
entered_digit: .byte 0

zero_number:
    stz number
    stz number+1
    stz number+2
    rts

append_digit:
    sta entered_digit
    jsr double_number
    ldx #2
@copy:
    lda number,x
    sta doubled,x
    dex
    bpl @copy
    jsr double_number
    jsr double_number
    clc
    lda number
    adc doubled
    sta number
    lda number+1
    adc doubled+1
    sta number+1
    lda number+2
    adc doubled+2
    sta number+2
    lda number
    clc
    adc entered_digit
    sta number
    bcc @done
    inc number+1
    bne @done
    inc number+2
@done:
    rts
double_number:
    asl number
    rol number+1
    rol number+2
    rts

show_number:
    ldx encoding
    cpx #BASIC_FLOAT
    beq show_float
    cpx #BINARY_LE
    beq @binary
    ldy #0
    cpx #BCD_BYTE
    beq @last_byte
    cpx #BCD_LE
    bne :+
    iny
:
    lda (value_ptr),y
    jsr print_bcd_byte
    tya
    eor #1
    tay
@last_byte:
    lda (value_ptr),y
    jmp print_bcd_byte
@binary:
    jsr zero_number
    lda (value_ptr)
    sta number
    ldy #1
    lda (value_ptr),y
    sta number+1
    jmp emit_number

print_bcd_byte:
    pha
    lsr
    lsr
    lsr
    lsr
    jsr @nibble
    pla
    and #$0F
@nibble:
    cmp #10
    bcc :+
    lda #'?'-'0'
:
    ora #'0'
    jmp hgr_char

show_float:
    jsr zero_number
    lda (value_ptr)
    cmp #$81
    bcc emit_number
    cmp #$92                  ; 2^17 and above exceed five decimal places.
    bcs @large
    tax
    ldy #1
    lda (value_ptr),y
    bmi @zero
    ora #$80
    sta number+2
    iny
    lda (value_ptr),y
    sta number+1
    iny
    lda (value_ptr),y
    sta number
@shift:
    lsr number+2
    ror number+1
    ror number
    inx
    cpx #$98
    bcc @shift
    lda number+2
    cmp #^100000
    bne @limit
    lda number+1
    cmp #>100000
    bne @limit
    lda number
    cmp #<100000
@limit:
    bcc emit_number
@large:
    lda #<large_value
    ldx #>large_value
    jmp print
@zero:
    jmp emit_number
large_value: .asciiz ">99999"

emit_number:
    jsr decimal_digits
    ldx #0
@skip:
    lda digits,x
    bne @digit
    inx
    cpx #4
    bcc @skip
@digit:
    lda digits,x
    ora #'0'
    jsr hgr_char
    inx
    cpx #5
    bcc @digit
    rts

; Successive subtraction yields five decimal digits from a 24-bit integer.
decimal_digits:
    ldx #0
@place:
    stz digits,x
@subtract:
    sec
    lda number
    sbc place_lo,x
    tay
    lda number+1
    sbc place_hi,x
    sta remainder_hi
    lda number+2
    sbc #0
    bcc @next
    sta number+2
    lda remainder_hi
    sta number+1
    sty number
    inc digits,x
    bra @subtract
@next:
    inx
    cpx #5
    bcc @place
    rts
place_lo: .byte <10000, <1000, 100, 10, 1
place_hi: .byte >10000, >1000, 0, 0, 0
remainder_hi: .byte 0

encode_value:
    ldx encoding
    cpx #BASIC_FLOAT
    beq encode_float
    cpx #BINARY_LE
    bne @bcd
    lda number
    sta new_field
    lda number+1
    sta new_field+1
    rts
@bcd:
    jsr decimal_digits
    ldy #0
    lda encoding
    cmp #BCD_BYTE
    beq @units
    cmp #BCD_LE
    bne :+
    iny
:
    lda digits+1
    asl
    asl
    asl
    asl
    ora digits+2
    sta new_field,y
    tya
    eor #1
    tay
@units:
    lda digits+3
    asl
    asl
    asl
    asl
    ora digits+4
    sta new_field,y
    rts

encode_float:
    ldx #0
    stz new_field+1
    stz new_field+2
    stz new_field+3
    stz new_field+4
    lda number
    ora number+1
    ora number+2
    beq @done
    ldx #$98
@normalize:
    lda number+2
    bmi @mantissa
    jsr double_number
    dex
    bra @normalize
@mantissa:
    and #$7F
    sta new_field+1
    lda number+1
    sta new_field+2
    lda number
    sta new_field+3
@done:
    stx new_field
    rts

; BEVERY preserves the Applesoft VARTAB, ARYTAB, STREND and FRETOP pointers
; followed by the original variable area from $780A. A new game can add
; scalars before the arrays, so fixed offsets would edit the wrong bytes.
locate_basic_character:
    stz basic_food
    stz basic_food+1
    stz name_length
    lda SAVE_DATA
    cmp #$0A
    jne @invalid
    lda SAVE_DATA+1
    cmp #$78
    jne @invalid
    ldy #2
    jsr basic_pointer
    jcs @invalid
    stx array_start
    sta array_start+1
    txa
    sec
    sbc SAVE_DATA
    tax
    lda array_start+1
    sbc #>SAVE_DATA
    jcc @invalid
    ; Check that the first array is C(9) before deriving its numeric fields.
    lda array_start+1
    cmp #$AD
    jcs @invalid
    ldy #6
@header:
    lda (array_start),y
    cmp basic_c_header,y
    jne @invalid
    dey
    bpl @header
    lda array_start
    clc
    adc #7
    sta record
    lda array_start+1
    adc #0
    sta record+1
    lda #$0A
    sta variable
    lda #>SAVE_DATA
    sta variable+1
@scalar:
    lda variable+1
    cmp array_start+1
    bcc @scan
    jne @invalid
    lda variable
    cmp array_start
    beq @finish
    jcs @invalid
@scan:
    lda (variable)
    cmp #'N'
    beq @name
    cmp #'F'
    bne @next
    ldy #1
    lda (variable),y
    cmp #'O'
    bne @next
    lda variable
    clc
    adc #2
    sta basic_food
    lda variable+1
    adc #0
    sta basic_food+1
    bra @next
@name:
    ldy #1
    lda (variable),y
    cmp #('A'|$80)
    bne @next
    iny
    lda (variable),y
    beq @next
    cmp #16
    bcs @invalid
    sta name_length
    iny
    lda (variable),y
    sta character_name
    iny
    lda (variable),y
    cmp #$78
    bcc @invalid
    cmp #$96
    bcs @invalid
    clc
    adc #$18
    sta character_name+1
    lda character_name
    clc
    adc name_length
    lda character_name+1
    adc #0
    cmp #$AE
    bcs @invalid
@next:
    clc
    lda variable
    adc #7
    sta variable
    bcc @scalar
    inc variable+1
    bra @scalar
@finish:
    lda name_length
    beq @invalid
    lda basic_food+1
    beq @invalid
    jsr member_exists
    bcc @invalid
    clc
    rts
@invalid:
    sec
    rts

basic_pointer:
    ldx SAVE_DATA,y
    lda SAVE_DATA+1,y
    cmp #$78
    bcc @invalid
    cmp #$96
    bcs @invalid
    clc
    adc #$18
    clc
    rts
@invalid:
    sec
    rts
basic_c_header: .byte 'C', 0, $39, 0, 1, 0, 10
basic_food: .word 0

; Save tables follow the order of the launcher edition menus.
u3_active: .asciiz "Active party"
u3_roster: .asciiz "Character roster"
menu u3_edit_types, editor_heading3, u3_edit_items, 2, 76
u3_edit_items:
    item 'P', u3_active
    item 'R', u3_roster

.macro save_set path_name, size, count, stride, name_at, name_max
    .word path_name, size
    .byte count, stride, name_at, name_max
.endmacro
.macro exodus_sets party, roster
    save_set party, 256, 4, 64, 0, 14
    save_set roster, 1280, 20, 64, 0, 14
.endmacro

save_sets:
    save_set u1_original_save, 7680, 1, 0, 0, 0
    save_set u1_remake_save, 458, 1, 64, $4B, 14
ultima2_sets:
    save_set u2_rev3_save, 256, 1, 64, 0, 16
    save_set u2_trilogy_save, 256, 1, 64, 0, 16
    save_set u2_dhgr_save, 256, 1, 64, 0, 16
ultima3_sets:
    exodus_sets exodus_party, exodus_roster
    exodus_sets egypt_party, egypt_roster
    exodus_sets pirate_party, pirate_roster
    exodus_sets slavelords_party, slavelords_roster
    exodus_sets spaceship_party, spaceship_roster
ultima4_set:
    save_set u4_save, 512, 8, 32, 0, 16
ultima5_set:
    save_set u5_save, 1024, 16, 16, 0, 8

pathname u1_original_save, "/U8/U1.1981/BEVERY"
pathname u1_remake_save, "/U8/ULTIMA.I/U1.VARS"
pathname u2_rev3_save, "/U8/U2.REV3/P/PLAYER"
pathname u2_trilogy_save, "/U8/PLY/PLAYER"
pathname u2_dhgr_save, "/U8/U2.DHGR/P/PLAYER"
pathname exodus_party, "/U8/ULTIMA.III/ULTIMA3/PLRS"
pathname exodus_roster, "/U8/ULTIMA.III/ULTIMA3/ROST"
pathname egypt_party, "/U8/U3.EGYPT/ULTIMA3/PLRS"
pathname egypt_roster, "/U8/U3.EGYPT/ULTIMA3/ROST"
pathname pirate_party, "/U8/U3.PIRATE/ULTIMA3/PLRS"
pathname pirate_roster, "/U8/U3.PIRATE/ULTIMA3/ROST"
pathname slavelords_party, "/U8/U3.SLAVELORDS/ULTIMA3/PLRS"
pathname slavelords_roster, "/U8/U3.SLAVELORDS/ULTIMA3/ROST"
pathname spaceship_party, "/U8/U3.SPACESHIP/ULTIMA3/PLRS"
pathname spaceship_roster, "/U8/U3.SPACESHIP/ULTIMA3/ROST"
pathname u4_save, "/U8/ULTIMA.IV/BRITANNIA/ROST"
pathname u5_save, "/U8/ULTIMA.V/BRITANNIA/ROSTER"

.macro field label, offset, format, limit
    .word label
    .byte offset, format, <limit, >limit, ^limit
.endmacro

game_fields: .word u1_fields, u2_fields, u3_fields, u4_fields, u5_fields
u1_basic_fields:
    field strength,      5, BASIC_FLOAT,  99
    field agility,      10, BASIC_FLOAT,  99
    field stamina,      15, BASIC_FLOAT,  99
    field charisma,     20, BASIC_FLOAT,  99
    field wisdom,       25, BASIC_FLOAT,  99
    field intelligence, 30, BASIC_FLOAT,  99
    field food,        $FF, BASIC_FLOAT, 99999
    field gold,         35, BASIC_FLOAT, 99999
    field hit_points,    0, BASIC_FLOAT, 99999
    .word 0
u1_fields:
    field strength,     $5B, BINARY_LE,   99
    field agility,      $5D, BINARY_LE,   99
    field stamina,      $5F, BINARY_LE,   99
    field charisma,     $61, BINARY_LE,   99
    field wisdom,       $63, BINARY_LE,   99
    field intelligence, $65, BINARY_LE,   99
    field food,         $78, BINARY_LE, 9999
    field gold,         $67, BINARY_LE, 65535
    field hit_points,   $59, BINARY_LE, 9999
    field experience,   $7A, BINARY_LE, 9999
    .word 0
u2_fields:
    field strength,     $15, BCD_BYTE,   99
    field agility,      $16, BCD_BYTE,   99
    field stamina,      $17, BCD_BYTE,   99
    field charisma,     $18, BCD_BYTE,   99
    field wisdom,       $19, BCD_BYTE,   99
    field intelligence, $1A, BCD_BYTE,   99
    field food,         $1D, BCD_BE,  9999
    field gold,         $22, BCD_BE,  9999
    field hit_points,   $1B, BCD_BE,  9999
    field experience,   $20, BCD_BE,  9999
    .word 0
u3_fields:
    field strength,     $12, BCD_BYTE,   99
    field dexterity,    $13, BCD_BYTE,   99
    field intelligence, $14, BCD_BYTE,   99
    field wisdom,       $15, BCD_BYTE,   99
    field food,         $20, BCD_BE,  9999
    field gold,         $23, BCD_BE,  9999
    field hit_points,   $1A, BCD_BE,  9999
    field max_hp,       $1C, BCD_BE,  9999
    field experience,   $1E, BCD_BE,  9999
    field magic,        $19, BCD_BYTE,   99
    .word 0
u4_fields:
    field strength,     $13, BCD_BYTE,   50
    field dexterity,    $14, BCD_BYTE,   50
    field intelligence, $15, BCD_BYTE,   50
    field magic,        $16, BCD_BYTE,   99
    field hit_points,   $18, BCD_BE,   999
    field max_hp,       $1A, BCD_BE,   999
    field experience,   $1C, BCD_BE,  9999
    .word 0
u4_supplies:
    field food,         $10, BCD_BE,  9999
    field gold,         $13, BCD_BE,  9999
    .word 0
u5_fields:
    field strength,      4, BCD_BYTE,   30
    field intelligence,  5, BCD_BYTE,   30
    field dexterity,     6, BCD_BYTE,   30
    field magic,         7, BCD_BYTE,   99
    field hit_points,    8, BCD_BE,   9999
    field max_hp,       10, BCD_BE,   9999
    field experience,   12, BCD_BE,   9999
    .word 0
u5_supplies:
    field food,          0, BCD_LE,  9999
    field gold,          2, BCD_LE,  9999
    field keys,          4, BCD_BYTE,   99
    field gems,          5, BCD_BYTE,   99
    field torches,       6, BCD_BYTE,   99
    .word 0

strength:     .asciiz "Strength"
agility:      .asciiz "Agility"
stamina:      .asciiz "Stamina"
charisma:     .asciiz "Charisma"
wisdom:       .asciiz "Wisdom"
intelligence: .asciiz "Intelligence"
dexterity:    .asciiz "Dexterity"
food:         .asciiz "Food"
gold:         .asciiz "Gold"
hit_points:   .asciiz "Hit points"
max_hp:       .asciiz "Maximum hit points"
experience:   .asciiz "Experience"
magic:        .asciiz "Magic points"
keys:         .asciiz "Keys"
gems:         .asciiz "Gems"
torches:      .asciiz "Torches"
