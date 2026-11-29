; Import one edition as a recoverable transaction. The source is read only
; through iv_open/iv_read. All destination writes use file references opened
; on the launch unit. ProDOS handles sparse file allocation and its bitmap.
;
; IMPORT.STATE starts as 512 zero bytes. Starting at offset 512, each file in
; manifest order has one flag: 0 = identical, 1 = followed by its new bytes.
; Commit the eight-byte header only AFTER closing the complete staged payload.
; A nonzero header survives reset and replays without needing the old disk.
IC_GROUP = $10
IC_ITEM  = $12
IC_TEXT  = $14
IC_JOURNAL_BUF = $9000        ; ProDOS 1 KB open-file buffers
IC_TARGET_BUF  = $9400
IC_COMPARE = $9E00            ; 512 bytes for current destination block
IC_STAGE = 0
IC_VERIFY = 1
IC_APPLY = 2
IC_EDITION_COUNT = 12

; A = edition number in the launcher's order. C set and A = ProDOS error
; on failure. import_pending is nonzero if replay is still required.
import_copy_edition:
    cmp #IC_EDITION_COUNT
    jcs ic_bad_data
    sta ic_requested
    lda iv_unit
    cmp import_boot_unit
    jeq ic_wrong_unit
    jsr import_resume
    bcs @done
    lda ic_requested
    sta ic_edition
    jsr ic_open_journal
    bcs @done
    jsr ic_seek_payload
    bcs @close
    stz ic_mode
    stz ic_changed
    stz ic_extra
    stz ic_extra+1
    jsr ic_walk
@close:
    jsr ic_finish_journal
    bcs @discard
    lda ic_changed
    beq @unchanged
    jsr ic_check_space
    bcs @discard
    ; Keep status and data in separate blocks, so a later payload write
    ; cannot accidentally publish a half-staged edition.
    jsr ic_open_journal
    bcs @done
    lda #$A5
    sta ic_header
    lda ic_edition
    sta ic_header+1
    eor #$FF
    sta ic_header+2
    lda #1
    sta ic_header+3
    lda ic_sum
    sta ic_header+4
    lda ic_sum+1
    sta ic_header+5
    lda #'U'
    sta ic_header+6
    lda #'8'
    sta ic_header+7
    lda #1                    ; Conservative if the marker write fails.
    sta import_pending
    jsr ic_header_io
    jsr ic_write
    jsr ic_finish_journal
    bcs @done
    jmp import_resume
@unchanged:
    jmp ic_release_space
@discard:
    ; No marker has been written. Discard the partial staging area if the
    ; disk still accepts writes, then report the original failure.
    pha
    jsr ic_release_space
    pla
    sec
@done:
    rts

; Check the boot disk journal and finish its pending edition if necessary.
; No source disk needed. Reset/power loss during replay repeats the same data.
import_resume:
    lda #1
    sta import_pending
    jsr ic_open_journal
    jcs @done
    jsr ic_header_io
    jsr ic_read
    jcs @close
    lda ic_header
    jeq @idle
    cmp #$A5
    bne @corrupt
    lda ic_header+1
    cmp #IC_EDITION_COUNT
    bcs @corrupt
    sta ic_edition
    eor ic_header+2
    cmp #$FF
    bne @corrupt
    lda ic_header+3
    cmp #1
    bne @corrupt
    lda ic_header+6
    cmp #'U'
    bne @corrupt
    lda ic_header+7
    cmp #'8'
    bne @corrupt
    lda #IC_VERIFY
    sta ic_mode
@pass:
    jsr ic_seek_payload
    bcs @close
    jsr ic_walk
    bcs @close
    lda ic_sum
    cmp ic_header+4
    bne @corrupt
    lda ic_sum+1
    cmp ic_header+5
    bne @corrupt
    inc ic_mode
    lda ic_mode
    cmp #IC_APPLY
    beq @pass
    jsr ic_finish_journal_ok
    bcs @done
    ; Every target file was closed successfully. Clear the marker before
    ; trimming the journal. Interrupted cleanup is safe in either state.
    jsr ic_open_journal
    bcs @done
    ldx #7
@clear:
    stz ic_header,x
    dex
    bpl @clear
    jsr ic_header_io
    jsr ic_write
    jsr ic_finish_journal
    bcs @done
    stz import_pending
    jmp ic_release_space
@corrupt:
    jsr ic_bad_data
    bra @close
@idle:
    stz import_pending
    ; A reset while staging leaves no pending saves, but the old scratch
    ; payload may still occupy hundreds of blocks. Reclaim it on entry.
    lda ic_jref
    sta ic_eof+1
    jsr MLI
    .byte $D1
    .word ic_eof
    bcs @close
    lda ic_eof+3
    eor #2
    ora ic_eof+2
    ora ic_eof+4
    beq @close                 ; GET_EOF left carry clear.
    lda ic_jref
    sta ic_trim+1
    jsr MLI
    .byte $D0
    .word ic_trim
@close:
    jsr ic_finish_journal
@done:
    rts

ic_release_space:
    jsr ic_open_journal
    bcs @done
    lda ic_jref
    sta ic_trim+1
    jsr MLI
    .byte $D0                   ; SET_EOF back to its single header block
    .word ic_trim
    jmp ic_finish_journal
@done:
    rts

ic_seek_payload:
    lda ic_jref
    sta ic_seek+1
    jsr MLI
    .byte $CE
    .word ic_seek
    rts

ic_walk:
    stz ic_sum
    stz ic_sum+1
    lda ic_edition
    asl
    tax
    lda import_editions,x
    sta IC_GROUP
    lda import_editions+1,x
    sta IC_GROUP+1
@group:
    ldy #0
    lda (IC_GROUP),y
    sta IC_TEXT
    iny
    lda (IC_GROUP),y
    sta IC_TEXT+1
    ora IC_TEXT
    beq @done
    iny
    lda (IC_GROUP),y
    sta IC_ITEM
    iny
    lda (IC_GROUP),y
    sta IC_ITEM+1
    ldy #0
    ldx #4                      ; "/U8/" stays in the first four bytes
@dir:
    lda (IC_TEXT),y
    beq @slash
    inx
    sta ic_path,x
    iny
    bra @dir
@slash:
    inx
    lda #'/'
    sta ic_path,x
    stx ic_dir_len
@file:
    ldy #0
    lda (IC_ITEM),y
    sta ic_length
    iny
    lda (IC_ITEM),y
    sta ic_length+1
    ora ic_length
    beq @next_group
    ldx ic_dir_len
    ldy #5                      ; size, auxiliary type, file type, basename
@name:
    lda (IC_ITEM),y
    beq @copy
    inx
    sta ic_path,x
    iny
    bra @name
@copy:
    stx ic_path
    iny
    sty ic_entry_len
    jsr ic_one_file
    bcs @error
    lda ic_entry_len
    clc
    adc IC_ITEM
    sta IC_ITEM
    bcc @file
    inc IC_ITEM+1
    bra @file
@next_group:
    lda #4
    clc
    adc IC_GROUP
    sta IC_GROUP
    bcc @group
    inc IC_GROUP+1
    bra @group
@done:
    clc
@error:
    rts

ic_one_file:
    lda ic_mode
    bne @recover
    lda #<ic_path
    ldx #>ic_path
    jsr iv_open
    bcs @error
    lda iv_eof+2
    bne @bad
    lda iv_eof
    cmp ic_length
    bne @bad
    lda iv_eof+1
    cmp ic_length+1
    bne @bad
    ldy #2
    lda (IC_ITEM),y
    cmp iv_aux
    bne @bad
    iny
    lda (IC_ITEM),y
    cmp iv_aux+1
    bne @bad
    iny
    lda (IC_ITEM),y
    cmp iv_type
    bne @bad
    jsr ic_open_target
    bcs @error
    jsr ic_stage_file
    jmp ic_finish_target
@recover:
    jsr ic_flag_io
    jsr ic_jread
    bcs @error
    lda ic_flag
    beq @skip
    cmp #1
    bne @bad
    jsr ic_open_target
    bcs @error
    jsr ic_replay_file
    jmp ic_finish_target
@bad:
    jmp ic_bad_data
@skip:
    clc
@error:
    rts

; Check both file layouts before staging. Compare the full contents to
; avoid transferring hundreds of untouched world/map files to the journal.
ic_stage_file:
    stz ic_flag
    jsr ic_first_block
@compare:
    lda ic_block
    jsr iv_read
    jcs @done
    jsr ic_chunk
    lda ic_tref
    sta ic_io+1
    lda #>IC_COMPARE
    sta ic_buffer+1
    jsr ic_read
    bcs @done
    ldx ic_chunk_size+1
    ldy #0
    lda #>IV_DATA
    sta @source+2
    lda #>IC_COMPARE
    sta @target+2
@page:
    cpx #0
    bne @byte
    cpy ic_chunk_size
    beq @next
@byte:
@source:
    lda IV_DATA,y
@target:
    cmp IC_COMPARE,y
    bne @changed
    iny
    bne @page
    inc @source+2
    inc @target+2
    dex
    bra @page
@next:
    jsr ic_next_block
    bne @compare
    bra @flag
@changed:
    lda ic_access
    and #2
    beq ic_access_error
    jsr ic_count_holes
    lda #1
    sta ic_flag
    sta ic_changed
@flag:
    jsr ic_flag_io
    jsr ic_jwrite
    bcs @done
    lda ic_flag
    beq @done
    jsr ic_first_block
@stage:
    lda ic_block
    jsr iv_read
    bcs @done
    jsr ic_chunk
    lda ic_jref
    sta ic_io+1
    jsr ic_jwrite
    bcs @done
    jsr ic_next_block
    bne @stage
    clc
@done:
    rts
ic_access_error:
    lda #$4E
    sec
    rts

ic_replay_file:
    lda ic_access
    and #2
    beq ic_access_error
    jsr ic_first_block
@block:
    jsr ic_chunk
    lda ic_jref
    sta ic_io+1
    jsr ic_jread
    bcs @done
    lda ic_mode
    cmp #IC_APPLY
    bne @next
    lda ic_tref
    sta ic_io+1
    jsr ic_write
    bcs @done
@next:
    jsr ic_next_block
    bne @block
    clc
@done:
    rts

ic_first_block:
    stz ic_block
    lda ic_length
    sta ic_left
    lda ic_length+1
    sta ic_left+1
    rts
ic_chunk:
    stz ic_buffer
    lda #>IV_DATA
    sta ic_buffer+1
    lda ic_left+1
    cmp #2
    bcc @tail
    lda #2
    ldx #0
    bra @size
@tail:
    ldx ic_left
@size:
    stx ic_chunk_size
    sta ic_chunk_size+1
    rts
ic_next_block:
    sec
    lda ic_left
    sbc ic_chunk_size
    sta ic_left
    lda ic_left+1
    sbc ic_chunk_size+1
    sta ic_left+1
    inc ic_block
    ora ic_left
    rts

ic_open_target:
    lda #<ic_path
    ldx #>ic_path
    jsr ic_get_info
    bcs @done
    ldy #2
    lda (IC_ITEM),y
    cmp ic_file_aux
    bne @bad
    iny
    lda (IC_ITEM),y
    cmp ic_file_aux+1
    bne @bad
    iny
    lda (IC_ITEM),y
    cmp ic_file_type
    bne @bad
    lda #<ic_path
    ldx #>ic_path
    ldy #>IC_TARGET_BUF
    jsr ic_open_bound
    bcs @done
    sta ic_tref
    sta ic_eof+1
    jsr MLI
    .byte $D1
    .word ic_eof
    bcs @close
    lda ic_eof+4
    bne @bad_open
    lda ic_eof+3
    cmp ic_length+1
    bne @bad_open
    lda ic_eof+2
    cmp ic_length
    bne @bad_open
    clc
@done:
    rts
@bad_open:
    jsr ic_bad_data
@close:
    jmp ic_finish_target
@bad:
    jmp ic_bad_data

; Writing the whole file through ProDOS can allocate currently sparse blocks
; even when the incoming bytes are zero. Count them before publishing the
; journal, so a full disk can still discard staging and keep the old edition.
ic_count_holes:
    lda ic_length
    sec
    sbc #1
    lda ic_length+1
    sbc #0
    lsr
    inc                         ; ceil(byte length / 512)
    cmp #2
    bcc :+
    inc                         ; one sapling index for a multi-block save
:
    ldx ic_blocks_used+1
    bne @done
    sec
    sbc ic_blocks_used
    bcc @done
    clc
    adc ic_extra
    sta ic_extra
    bcc @done
    inc ic_extra+1
@done:
    rts

ic_check_space:
    lda ic_extra
    ora ic_extra+1
    beq @enough
    lda #<ic_volume_path
    ldx #>ic_volume_path
    jsr ic_get_info
    bcs @done
    lda ic_file_aux
    sec
    sbc ic_blocks_used
    tax
    lda ic_file_aux+1
    sbc ic_blocks_used+1
    bcc @full
    cmp ic_extra+1
    bcc @full
    bne @enough
    cpx ic_extra
    bcc @full
@enough:
    clc
@done:
    rts
@full:
    lda #$48
    sec
    rts

ic_get_info:
    sta ic_info+1
    stx ic_info+2
    jsr boot_only
    bcs @done
    jsr MLI
    .byte $C4
    .word ic_info
    jsr ic_check_unit
    jmp boot_restore
@done:
    rts

ic_open_journal:
    lda #<ic_journal_path
    ldx #>ic_journal_path
    ldy #>IC_JOURNAL_BUF
    jsr ic_open_bound
    bcs @done
    sta ic_jref
@done:
    rts

; OPEN may establish a reference even when a duplicate volume's cached VCB
; was selected. Check DEVNUM before permitting a write on that reference.
ic_open_bound:
    sta ic_open+1
    stx ic_open+2
    sty ic_open+4
    jsr boot_only
    bcs @done
    jsr MLI
    .byte $C8
    .word ic_open
    bcs @restore
    jsr ic_check_unit
    bcc @restore
    lda ic_open+5
    sta ic_close+1
    jsr MLI
    .byte $CC
    .word ic_close
    jsr ic_wrong_unit
@restore:
    jsr boot_restore
    bcs @done
    lda ic_open+5
@done:
    rts
ic_check_unit:
    bcs @done
    lda $BF30
    and #$F0
    cmp import_boot_unit
    bne ic_wrong_unit
    clc
@done:
    rts
ic_wrong_unit:
    lda #$57
    sec
    rts
ic_bad_data:
    lda #$4B
    sec
    rts

ic_finish_journal_ok:
    clc
ic_finish_journal:
    ldx ic_jref
    bra ic_finish
ic_finish_target:
    ldx ic_tref
ic_finish:
    stx ic_close+1
    bcc @close
    pha                          ; A later CLOSE must not hide the I/O error.
    jsr @close
    pla
    sec
    rts
@close:
    jsr MLI
    .byte $CC
    .word ic_close
    rts

ic_header_io:
    lda #<ic_header
    ldx #>ic_header
    ldy #8
    bra ic_short_io
ic_flag_io:
    lda #<ic_flag
    ldx #>ic_flag
    ldy #1
ic_short_io:
    sta ic_buffer
    stx ic_buffer+1
    sty ic_chunk_size
    stz ic_chunk_size+1
    lda ic_jref
    sta ic_io+1
    rts
ic_jwrite:
    jsr ic_checksum
    jmp ic_write
ic_jread:
    jsr ic_read
    bcs ic_io_done
    jsr ic_checksum
    clc
    rts
ic_read:
    jsr MLI
    .byte $CA
    .word ic_io
    bra ic_io_result
ic_write:
    jsr MLI
    .byte $CB
    .word ic_io
ic_io_result:
    bcs ic_io_done
    lda ic_actual
    cmp ic_chunk_size
    bne ic_short
    lda ic_actual+1
    cmp ic_chunk_size+1
    bne ic_short
    clc
ic_io_done:
    rts
ic_short:
    lda #$27
    sec
    rts

; Two running eight-bit sums cover flags and data in manifest order.
ic_checksum:
    lda ic_buffer
    sta IC_TEXT
    lda ic_buffer+1
    sta IC_TEXT+1
    ldx ic_chunk_size+1
    ldy #0
@loop:
    cpx #0
    bne @byte
    cpy ic_chunk_size
    beq @done
@byte:
    lda (IC_TEXT),y
    clc
    adc ic_sum
    sta ic_sum
    clc
    adc ic_sum+1
    sta ic_sum+1
    iny
    bne @loop
    inc IC_TEXT+1
    dex
    bra @loop
@done:
    rts

ic_open: .byte 3
    .word 0, 0
    .byte 0
ic_close: .byte 1, 0
ic_seek: .byte 2, 0, 0, 2, 0
ic_trim: .byte 2, 0, 0, 2, 0
ic_eof: .byte 2, 0, 0, 0, 0
ic_io: .byte 4, 0
ic_buffer: .word 0
ic_chunk_size: .word 0
ic_actual: .word 0
ic_info: .byte 10
    .word 0
ic_access: .byte 0
ic_file_type: .byte 0
ic_file_aux: .word 0
    .byte 0                    ; storage type
ic_blocks_used: .word 0
    .res 8, 0
ic_volume_path: .byte 3, "/U8"
ic_journal_path: .byte 16, "/U8/IMPORT.STATE"
ic_path: .byte 0, "/U8/"
    .res 60, 0
ic_header: .res 8, 0
import_pending: .byte 0
ic_edition: .byte 0
ic_requested: .byte 0
ic_mode: .byte 0
ic_changed: .byte 0
ic_flag: .byte 0
ic_sum: .word 0
ic_extra: .word 0
ic_length: .word 0
ic_left: .word 0
ic_block: .byte 0
ic_dir_len: .byte 0
ic_entry_len: .byte 0
ic_jref: .byte 0
ic_tref: .byte 0
