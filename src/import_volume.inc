; Read one save file from a physical ProDOS unit. Both Ultim8 disks can
; be named U8. No source operation resolves a pathname through the MLI.
IV_DATA  = $9800                 ; Result of iv_read, 512 bytes.
IV_DIR   = $9A00
IV_INDEX = $9C00
iv_path  = $1C
iv_entry = $1E

; A = ProDOS unit. Verify the volume header and the Ultim8 system file.
; The launcher records import_boot_unit from DEVNUM before its first MLI.
iv_probe:
    and #$F0
    cmp import_boot_unit
    beq iv_invalid
    sta iv_unit
    and #$70
    beq iv_invalid              ; ProDOS 2.4.3 has slots 1 through 7.
    lda #2
    ldx #0
    sta iv_block
    stx iv_block+1
    lda #>IV_DIR
    jsr iv_raw
    bcs @done
    lda IV_DIR+4
    cmp #$F2
    bne iv_invalid
    lda IV_DIR+5
    cmp #'U'
    bne iv_invalid
    lda IV_DIR+6
    cmp #'8'
    bne iv_invalid
    lda IV_DIR+$29
    sta iv_limit
    lda IV_DIR+$2A
    sta iv_limit+1
    lda #<iv_launcher
    ldx #>iv_launcher
    jsr iv_open
    bcs @done
    lda iv_type
    cmp #$FF
    bne iv_invalid
    lda iv_aux
    bne iv_invalid
    lda iv_aux+1
    cmp #$20
    bne iv_invalid
    lda iv_eof
    ora iv_eof+1
    ora iv_eof+2
    beq iv_invalid
    clc
@done:
    rts
iv_invalid:
    lda #$4B
    sec
    rts

; A/X = Pascal pathname, either /U8/DIR/FILE or DIR/FILE. On success
; expose the file's type, auxiliary type and 24-bit EOF. The index stays
; resident until the next iv_open/iv_probe. All saves fit in a sapling.
iv_open:
    sta iv_path
    stx iv_path+1
    lda (iv_path)
    beq iv_invalid
    sta iv_end
    ldy #1
    lda (iv_path),y
    cmp #'/'
    bne @relative
    lda iv_end
    cmp #5
    bcc iv_invalid
    iny
    lda (iv_path),y
    cmp #'U'
    bne iv_invalid
    iny
    lda (iv_path),y
    cmp #'8'
    bne iv_invalid
    iny
    lda (iv_path),y
    cmp #'/'
    bne iv_invalid
    iny
@relative:
    sty iv_pos
    lda #2
    sta iv_dir_key
    stz iv_dir_key+1
@component:
    ldy iv_pos
    ldx #0
@char:
    lda (iv_path),y
    cmp #'/'
    beq @separator
    cpx #15
    beq iv_invalid
    sta iv_name+1,x
    inx
    cpy iv_end
    beq @last
    iny
    bra @char
@separator:
    cpy iv_end
    beq iv_invalid
    cpx #0
    beq iv_invalid
    iny
    sty iv_pos
    stx iv_name
    jsr iv_find
    bcc @directory
    cmp #$46
    bne :+
    lda #$44                    ; A component directory is absent.
:
    sec
    rts
@directory:
    cmp #$D0
    bne iv_invalid
    lda iv_key
    sta iv_dir_key
    lda iv_key+1
    sta iv_dir_key+1
    bra @component
@last:
    stx iv_name
    jsr iv_find
    bcs @done
    sta iv_storage
    cmp #$20
    beq @file
    cmp #$10
    jne iv_invalid
@file:
    ldy #$10
    lda (iv_entry),y
    sta iv_type
    ldy #$1F
    lda (iv_entry),y
    sta iv_aux
    iny
    lda (iv_entry),y
    sta iv_aux+1
    ldy #$15
    ldx #0
@eof:
    lda (iv_entry),y
    sta iv_eof,x
    iny
    inx
    cpx #3
    bne @eof
    ; Largest logical byte is 511 for a seedling, 131071 for a sapling.
    ; Subtract one before checking, to accept exact block boundaries.
    sec
    lda iv_eof
    sbc #1
    lda iv_eof+1
    sbc #0
    tay
    lda iv_eof+2
    sbc #0
    bcc @empty
    cmp #2
    jcs iv_invalid
    lsr
    tya
    ror
    sta iv_last_block
    ldx iv_storage
    cpx #$10
    bne @index
    cmp #0
    jne iv_invalid
@empty:
    clc
@done:
    rts
@index:
    lda iv_key
    ldx iv_key+1
    ldy #>IV_INDEX
    jmp iv_load

; Find iv_name in the linked directory with key iv_dir_key. Validate
; the header layout and predecessor links (also breaks circular chains).
; Returns the storage type in A and saves the entry pointer and key.
iv_find:
    stz iv_prev
    stz iv_prev+1
    lda iv_dir_key
    ldx iv_dir_key+1
@block:
    ldy #>IV_DIR
    jsr iv_load
    jcs @done
    lda IV_DIR
    cmp iv_prev
    jne @invalid
    lda IV_DIR+1
    cmp iv_prev+1
    jne @invalid
    lda #>IV_DIR
    sta iv_entry+1
    lda #4
    sta iv_entry
    ldx #13
    lda iv_prev
    ora iv_prev+1
    bne @entry
    lda IV_DIR+$23
    cmp #39
    bne @invalid
    lda IV_DIR+$24
    cmp #13
    bne @invalid
    lda IV_DIR+4
    and #$F0
    ldy iv_dir_key+1
    bne @subdir
    ldy iv_dir_key
    cpy #2
    bne @subdir
    cmp #$F0
    bne @invalid
    bra @next                   ; Skip the volume directory header.
@subdir:
    cmp #$E0
    bne @invalid
    bra @next
@entry:
    lda (iv_entry)
    and #$0F
    cmp iv_name
    bne @next
    ldy iv_name
@compare:
    lda (iv_entry),y
    cmp iv_name,y
    bne @next
    dey
    bne @compare
    lda (iv_entry)
    and #$F0
    bne @found
@next:
    clc
    lda iv_entry
    adc #39
    sta iv_entry
    bcc :+
    inc iv_entry+1
:
    dex
    bne @entry
    lda iv_block
    sta iv_prev
    lda iv_block+1
    sta iv_prev+1
    lda IV_DIR+2
    ldx IV_DIR+3
    jne @block
    cmp #0
    jne @block
    lda #$46
    sec
@done:
    rts
@invalid:
    jmp iv_invalid
@found:
    pha
    ldy #$11
    lda (iv_entry),y
    sta iv_key
    iny
    lda (iv_entry),y
    sta iv_key+1
    bne :+
    lda iv_key
    cmp #3                      ; A file or subdirectory cannot own block 2.
    bcc @bad_entry
:
    lda iv_key+1
    cmp iv_limit+1
    bcc :+
    bne @bad_entry
    lda iv_key
    cmp iv_limit
    bcs @bad_entry
:
    ; Check the entry belongs to this directory. This also prevents an
    ; index or data block being mistaken for a directory continuation.
    ldy #$25
    lda (iv_entry),y
    cmp iv_dir_key
    bne @bad_entry
    iny
    lda (iv_entry),y
    cmp iv_dir_key+1
    bne @bad_entry
    pla
    clc
    rts
@bad_entry:
    pla
    jmp iv_invalid

; A = logical 512-byte block. Fill IV_DATA; a sparse block reads as zero.
iv_read:
    cmp iv_last_block
    beq @range_ok
    bcc @range_ok
@eof:
    lda #$4C
    sec
    rts
@range_ok:
    tay
    lda iv_eof
    ora iv_eof+1
    ora iv_eof+2
    beq @eof
    lda iv_storage
    cmp #$10
    bne @sapling
    lda iv_key
    ldx iv_key+1
    bra @data
@sapling:
    lda IV_INDEX,y
    ldx IV_INDEX+$100,y
    bne @allocated
    cmp #0
    bne @allocated
    ; A hole is a zero pointer in the index block. Some released
    ; Ultimore rosters have a hole even in their first logical block.
    ldx #0
@zero:
    sta IV_DATA,x
    sta IV_DATA+$100,x
    inx
    bne @zero
    clc
    rts
@allocated:
    cpx iv_key+1
    bne :+
    cmp iv_key                  ; The index is never its own data block.
    jeq iv_invalid
:
    cpx #0
    bne @data
    cmp #3
    jcc iv_invalid
@data:
    ldy #>IV_DATA
iv_load:
    ; Reject out-of-volume pointers, including the reserved boot blocks.
    cpx #0
    bne :+
    cmp #2
    jcc iv_invalid
:
    cpx iv_limit+1
    bcc @valid
    jne iv_invalid
    cmp iv_limit
    jcs iv_invalid
@valid:
    sta iv_block
    stx iv_block+1
    tya
iv_raw:
    sta iv_buffer+1
    jsr MLI
    .byte $80                   ; READ_BLOCK on the selected physical unit.
    .word iv_read_params
    rts

iv_read_params: .byte 3
iv_unit:        .byte 0
iv_buffer:      .word 0
iv_block:       .word 0
iv_limit:       .word 0
iv_dir_key:     .word 0
iv_prev:        .word 0
iv_key:         .word 0
iv_name:        .res 16, 0
iv_pos:         .byte 0
iv_end:         .byte 0
iv_last_block:  .byte 0
iv_storage:     .byte 0
iv_type:        .byte 0
iv_aux:         .word 0
iv_eof:         .res 3, 0
iv_launcher:    .byte 13, "ULTIM8.SYSTEM"
