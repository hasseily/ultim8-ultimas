.setcpu "65C02"

; TRANSFER loads at $8000. This replaces its floppy-only reader at $8188.
; DinkeyDOS already has the SmartPort unit and can scan ProDOS directories.
disk_in = $1586
disk_out = $1589
clear_text = $814F
print = $E000
key = $E015
show_avatar = $8E53
return_to_menu = $8F24

find_file = $D2ED
dir_block = $D2F2
dir_block_hi = $D2F6
read_block = $D363
file_name = $D5B9
block_buffer = $D600
entry = $75
block_number = $70
avatar = $BD04

    jsr read_avatar
    bcs failed
    jmp show_avatar
failed:
    jsr clear_text
    lda #$10
    sta $F9
    lda #$02
    sta $F8
    jsr print
    .repeat .strlen("Cannot read Ultima IV save."), i
        .byte .strat("Cannot read Ultima IV save.", i) | $80
    .endrepeat
    .byte 0
    jsr key
    jmp return_to_menu

read_avatar:
    jsr disk_in
    lda dir_block
    pha
    lda dir_block_hi
    pha
    lda #2
    sta dir_block
    stz dir_block_hi

    ldx #ultima4-names
    jsr open_dir
    bcs done
    ldx #britannia-names
    jsr open_dir
    bcs done
    ldx #roster-names
    jsr find
    bcs done

    ; The Ultima IV port keeps its 512-byte roster in a ProDOS seedling.
    ; The original transfer expects its first record after a DOS header.
    lda (entry)
    and #$F0
    cmp #$10
    bne invalid
    ldy #$15
    lda (entry),y
    bne invalid
    iny
    lda (entry),y
    cmp #2
    bne invalid
    iny
    lda (entry),y
    bne invalid
    ldy #$11
    lda (entry),y
    sta block_number
    iny
    lda (entry),y
    sta block_number+1
    ora block_number
    beq invalid
    ; The directory search leaves its read destination at $D600 or $D7xx.
    stz entry
    lda #>block_buffer
    sta entry+1
    jsr read_block
    bcs done

    ; The converter scans a NUL-terminated name and indexes eight classes.
    lda block_buffer
    beq invalid
    lda block_buffer+17
    cmp #8
    bcs invalid
    ldx #15
@name_end:
    lda block_buffer,x
    beq copy_avatar
    dex
    bne @name_end
invalid:
    sec
    bra done
copy_avatar:
    ; Match the original two-sector read, including the eight virtues at
    ; $BE04. The final four bytes of ROST were beyond those DOS sectors.
    ldx #0
@first_page:
    lda block_buffer,x
    sta avatar,x
    inx
    bne @first_page
@second_page:
    lda block_buffer+$100,x
    sta avatar+$100,x
    inx
    cpx #$FC
    bne @second_page
    clc
done:
    pla
    sta dir_block_hi
    pla
    sta dir_block
    jmp disk_out

open_dir:
    jsr find
    bcs @done
    lda (entry)
    and #$F0
    cmp #$D0
    bne @bad
    ldy #$11
    lda (entry),y
    sta dir_block
    iny
    lda (entry),y
    sta dir_block_hi
    ora dir_block
    beq @bad
    clc
@done:
    rts
@bad:
    sec
    rts

find:
    ldy #0
@copy:
    lda names,x
    sta file_name,y
    inx
    iny
    cmp #0
    bne @copy
    jmp find_file

names:
ultima4:   .byte 9, "ULTIMA.IV", 0
britannia: .byte 9, "BRITANNIA", 0
roster:    .byte 4, "ROST", 0
