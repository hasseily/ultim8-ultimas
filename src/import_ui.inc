; Import runs in a separate overlay at $6000. The launcher stops its music
; before entering, so disk scans and journal replay have exclusive use of I/O.
import_menu:
    jsr import_recover
@mount:
    lda #<im_mount
    ldx #>im_mount
    jsr screen
    jsr key
    cmp #$1B
    beq @exit
    cmp #13
    bne @mount
@scan:
    jsr im_scan
    lda im_count
    bne @choose_source
    lda #<im_none
    ldx #>im_none
    jsr screen
    jsr key
    cmp #$1B
    bne @scan
@exit:
    rts
@choose_source:
    stz im_device_index
@source:
    ldx im_device_index
    lda im_units,x
    sta im_source
    lda im_count
    cmp #1
    beq @select
    lda #<im_choose_disk
    ldx #>im_choose_disk
    jsr screen
    lda im_source
    jsr im_print_unit
    lda #<im_cycle
    ldx #>im_cycle
    jsr print
    jsr key
    cmp #$1B
    beq @mount
    cmp #13
    beq @select
    cmp #'N'
    bne @source
    inc im_device_index
    lda im_device_index
    cmp im_count
    bcc @source
    bra @choose_source
@select:
    jsr im_choose_editions
    bcs @mount
    jsr im_confirm
    bcs @select
    lda im_source
    jsr iv_probe
    bcs @missing
    jsr im_copy
    rts
@missing:
    lda #<im_changed
    ldx #>im_changed
    jsr screen
    jsr key
    jmp import_menu

im_scan:
    stz im_count
    lda $BF31
    cmp #14
    bcs @done
    sta im_scan_index
@device:
    ldx im_scan_index
    lda $BF32,x
    and #$F0
    beq @next
    cmp import_boot_unit
    beq @next
    sta im_source
    jsr iv_probe
    bcs @next
    ldx im_count
    lda im_source
    sta im_units,x
    inc im_count
@next:
    dec im_scan_index
    bpl @device
@done:
    rts

im_choose_editions:
    lda #<im_scope_menu
    ldx #>im_scope_menu
    ldy #0
    jsr choose_menu
    cmp #$1B
    beq @back
    stz im_first
    lda #12
    sta im_end
    cpx #0
    beq @done
    dex
    lda im_bases,x
    sta im_first
    cpx #3
    bcs @single
    txa
    asl
    tay
    lda im_edition_menus,y
    ldx im_edition_menus+1,y
    ldy #0
    jsr choose_menu
    cmp #$1B
    beq im_choose_editions
    txa
    clc
    adc im_first
    sta im_first
@single:
    lda im_first
    inc
    sta im_end
@done:
    clc
    rts
@back:
    sec
    rts

im_confirm:
    lda #<im_confirm_title
    ldx #>im_confirm_title
    jsr screen
    lda im_source
    jsr im_print_unit
    lda #<im_destination
    ldx #>im_destination
    jsr print
    lda import_boot_unit
    jsr im_print_unit
    lda #<im_replace
    ldx #>im_replace
    jsr print
    lda im_end
    sec
    sbc im_first
    cmp #1
    beq @one
    lda #<im_all
    ldx #>im_all
    jsr print
    bra @prompt
@one:
    lda im_first
    jsr im_print_edition
@prompt:
    lda #<im_approve
    ldx #>im_approve
    jsr print
@key:
    jsr key
    cmp #'I'
    beq @yes
    cmp #$1B
    bne @key
    sec
    rts
@yes:
    clc
    rts

im_copy:
    lda im_first
    sta im_current
@edition:
    lda #<im_copying
    ldx #>im_copying
    jsr screen
    lda im_current
    jsr im_print_edition
    lda im_current
    jsr import_copy_edition
    bcs @failed
    inc im_current
    lda im_current
    cmp im_end
    bcc @edition
    lda #<im_complete
    ldx #>im_complete
    jsr screen
    jmp key
@failed:
    pha
    lda #<im_failed
    ldx #>im_failed
    jsr screen
    lda im_current
    jsr im_print_edition
    pla
    jsr im_print_error
    lda import_pending
    beq @return
    lda #<im_recover_prompt
    ldx #>im_recover_prompt
    jsr print
    jsr key
    jsr import_recover
    lda #<im_recovered
    ldx #>im_recovered
    jsr screen
@return:
    lda #<im_failed_return
    ldx #>im_failed_return
    jsr print
    jmp key

; Called from both launcher startup and the Extras menu. Never return to
; a game while its files still require replay from the destination journal.
import_recover:
    jsr import_resume
    bcc @done
    pha
    lda #<im_recovery
    ldx #>im_recovery
    jsr screen
    pla
    jsr im_print_error
    lda #<im_retry
    ldx #>im_retry
    jsr print
    jsr key
    bra import_recover
@done:
    rts

im_print_error:
    sta im_error_code
    lda #<im_error_label
    ldx #>im_error_label
    jsr print
    lda im_error_code
    pha
    lsr
    lsr
    lsr
    lsr
    jsr im_hex
    pla
    and #$0F
    jsr im_hex
    lda im_error_code
    cmp #$2B
    beq @locked
    cmp #$4E
    beq @locked
    cmp #$48
    beq @full
    cmp #$44
    beq @layout
    cmp #$46
    beq @layout
    cmp #$4B
    bne @done
@layout:
    lda #<im_bad_save
    ldx #>im_bad_save
    jmp print
@full:
    lda #<im_full
    ldx #>im_full
    jmp print
@locked:
    lda #<im_locked
    ldx #>im_locked
    jmp print
@done:
    rts
im_hex:
    tax
    lda im_digits,x
    jmp hgr_char

im_print_edition:
    asl
    tay
    lda im_names,y
    ldx im_names+1,y
    jmp print

im_print_unit:
    pha
    and #$70
    lsr
    lsr
    lsr
    lsr
    ora #'0'
    sta im_slot_digit
    pla
    asl
    lda #'1'
    adc #0
    sta im_drive_digit
    lda #<im_slot
    ldx #>im_slot
    jmp print

menu im_scope_menu, heading_import, im_scope_items, 6, 76
im_scope_items:
    item 'A', im_all
    item '1', im_u1
    item '2', im_u2
    item '3', im_u3
    item '4', im_u4
    item '5', im_u5
im_edition_menus: .word im_menu1, im_menu2, im_menu3
menu im_menu1, heading_import, items1, 2, 76
menu im_menu2, heading_import, items2, 3, 76
menu im_menu3, heading_import, items3, 5, 76
im_bases: .byte 0,2,5,10,11
im_names: .word im_u1a,im_u1b,im_u2a,im_u2b,im_u2c
    .word name3,name3_egypt,name3_pirate,name3_slavelords,name3_spaceship,im_u4,im_u5
im_u1a: .asciiz "Ultima I - Original (1981)"
im_u1b: .asciiz "Ultima I - The Beginning (1986)"
im_u2a: .asciiz "Ultima II - Revision 3 (1982)"
im_u2b: .asciiz "Ultima II - Trilogy (1989)"
im_u2c: .asciiz "Ultima II - Beastie DHGR"
im_u1: .asciiz "Ultima I"
im_u2: .asciiz "Ultima II"
im_u3: .asciiz "Ultima III and Ultimore"
im_u4: .asciiz "Ultima IV"
im_u5: .asciiz "Ultima V"
im_all: .asciiz "All 12 editions"
im_mount: .byte "Import Saved Games",13,13
    .byte "Mount the old Ultim8 Ultimas HDV",13
    .byte "in another SmartPort drive.",13
    .byte "Keep this boot disk mounted.",13,13
    .byte "Return  Find disk     Esc  Back",0
im_none: .byte "No other Ultim8 disk found.",13,13
    .byte "Check the source HDV and drive.",13,13
    .byte "Return  Try again     Esc  Back",0
im_choose_disk: .byte "Choose the source Ultim8 disk",13,13,0
im_cycle: .byte 13,13,"N  Next drive   Return  Select",13,"Esc  Back",0
im_confirm_title: .byte "Import Saved Games",13,13,"Read from  ",0
im_destination: .byte 13,"Write to   ",0
im_replace: .byte 13,13,"Replace the saved games for",13,0
im_approve: .byte 13,13,"I  Import       Esc  Cancel",0
im_copying: .byte "Importing saved games",13,13,0
im_complete: .byte "Import complete.",13,13
    .byte "Unmount the source before playing.",13,13,"Press any key for Extras.",0
im_changed: .byte "Source disk unavailable.",13,13
    .byte "Mount the source HDV and try again.",13,13,"Press any key.",0
im_failed: .byte "Import stopped at",13,0
im_error_label: .byte 13,13,"Disk error $",0
im_full: .byte 13,"Boot disk is full.",0
im_locked: .byte 13,"Boot disk or save is locked.",0
im_bad_save: .byte 13,"Save file missing or incompatible.",0
im_failed_return: .byte 13,"Check both disks and try again.",13,13,"Press any key for Extras.",0
im_recovery: .byte "Import recovery",13,13,"Cannot finish on the boot disk.",0
im_recover_prompt: .byte 13,"Press any key for recovery.",0
im_recovered: .asciiz "Saved game recovery complete."
im_retry: .byte 13,"Check that the boot disk is writable.",13,13,"Press any key to retry.",0
im_digits: .byte "0123456789ABCDEF"
im_slot: .byte "Slot "
im_slot_digit: .byte "0, Drive "
im_drive_digit: .byte "0",0
im_units: .res 14,0
im_count: .byte 0
im_scan_index: .byte 0
im_device_index: .byte 0
im_source: .byte 0
im_first: .byte 0
im_end: .byte 0
im_current: .byte 0
im_error_code: .byte 0
