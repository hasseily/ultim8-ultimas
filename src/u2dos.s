.setcpu "65C02"
.macpack longbranch

MLI = $BF00
COUT = $FDED
IOBUF = $B700
LC_BACKUP = $A700
ZP_BACKUP = $B600
STREAM = $FA
DST = $FC

.import __CODE_LOAD__, __CODE_RUN__, __CODE_SIZE__
.export boot_game, inline, enter_player, enter_galactic, preserve_lc, activate_lc

.segment "BOOT"
    lda #<__CODE_LOAD__
    sta STREAM
    lda #>__CODE_LOAD__
    sta STREAM+1
    lda #<__CODE_RUN__
    sta DST
    lda #>__CODE_RUN__
    sta DST+1
    ldx #>__CODE_SIZE__
    ldy #0
@page:
    cpx #0
    beq @tail
@copy:
    lda (STREAM),y
    sta (DST),y
    iny
    bne @copy
    inc STREAM+1
    inc DST+1
    dex
    bra @page
@tail:
    cpy #<__CODE_SIZE__
    beq @start
    lda (STREAM),y
    sta (DST),y
    iny
    bra @tail
@start:
    jmp boot_game

.segment "CODE"
boot_game:
    lda #'B'
    sta side
    jsr inline
    .byte 4, "BRUN HELLO", 13, 0
    jmp io_error

enter_player:
    pha
    lda #'P'
    sta side
    pla
    rts

enter_galactic:
    pha
    lda #'G'
    sta side
    pla
    rts

; These entry points replace the original NUL-terminated inline
; print routines. Ctrl-D commands use the native ProDOS file calls.
inline:
    pla
    sta STREAM
    pla
    sta STREAM+1
@next:
    jsr next_char
    beq @done
    cmp #4
    beq @command
    ora #$80
    phx
    jsr COUT
    plx
    bra @next
@command:
    phx
    ldx #0
@collect:
    jsr next_char
    beq @rewind
    cmp #13
    beq @execute
    sta command,x
    inx
    cpx #63
    bcc @collect
    jmp io_error
@rewind:
    lda STREAM
    bne :+
    dec STREAM+1
:
    dec STREAM
@execute:
    stz command,x
    jsr exec_command
    plx
    bra @next
@done:
    lda STREAM+1
    pha
    lda STREAM
    pha
    ldy #0
    tya
    rts

next_char:
    inc STREAM
    bne :+
    inc STREAM+1
:
    lda (STREAM)
    and #$7F
    rts

exec_command:
    lda command
    cmp #'N'               ; NOMON sets DOS verbosity.
    jeq @return
    cmp #'B'
    jne io_error
    stz operation
    stz override
    lda command+1
    cmp #'R'
    beq @run
    cmp #'S'
    bne @load
    lda #2
    sta operation
@load:
    ldx #5
    bra @spaces
@run:
    lda #1
    sta operation
    ldx #4
@spaces:
    lda command,x
    cmp #' '
    bne @filename
    inx
    bra @spaces
@filename:
    lda side
    sta pathname+1
    ldy #3
@name_char:
    lda command,x
    beq @name_done
    cmp #','
    beq @name_done
    cmp #'!'
    beq @skip
    cmp #' '
    bne :+
    lda #'.'
:
    sta pathname,y
    iny
    cpy #19
    jcs io_error
@skip:
    inx
    bra @name_char
@name_done:
    dey
    sty pathname
    stz player_file
    lda pathname+3
    cmp #'H'
    bne @player_name
    lda #'B'
    sta pathname+1
    sta side
@player_name:
    ; The character record stays on the player side, even in space.
    lda pathname+3
    cmp #'P'
    bne @params
    lda pathname+4
    cmp #'L'
    bne @params
    inc player_file
    lda #'P'
    sta pathname+1
@params:
    lda command,x
    beq @file
    inx
    lda command,x
    pha
    inx
    lda command,x
    cmp #'$'
    jne io_error
    inx
    jsr parse_hex
    pla
    cmp #'A'
    beq @address
    cmp #'L'
    jne io_error
    lda number
    sta write_size
    lda number+1
    sta write_size+1
    bra @params
@address:
    inc override
    lda number
    sta io_address
    lda number+1
    sta io_address+1
    bra @params
@file:
    jsr access_file
    bcs @failed
    lda operation
    cmp #1
    bne @return
    ; Abandon both the print and command frames for a binary launch.
    pla
    pla
    pla
    jmp (io_address)
@failed:
    lda file_error
    cmp #$46
    jne io_error
    ; Some map areas have no talk file. Leave an empty dialogue buffer.
    lda pathname+3
    cmp #'T'
    jne io_error
    lda pathname+4
    cmp #'L'
    jne io_error
    stz $4F00
@return:
    rts

parse_hex:
    stz number
    stz number+1
@digit:
    lda command,x
    beq @done
    cmp #','
    beq @done
    cmp #'A'
    bcc :+
    sbc #'A'-'0'-10
:
    sec
    sbc #'0'
    cmp #16
    jcs io_error
    asl number
    rol number+1
    asl number
    rol number+1
    asl number
    rol number+1
    asl number
    rol number+1
    ora number
    sta number
    inx
    bra @digit
@done:
    rts

access_file:
    php
    sei
    cld
    ldx #0
@save_zp:
    lda $00,x
    sta ZP_BACKUP,x
    inx
    bne @save_zp
    lda $C018
    sta old_store
    sta $C000
    lda lc_active
    beq :+
    jsr swap_lc
:
    jsr file_io
    sta file_error
    lda lc_active
    beq :+
    jsr swap_lc
:
    bit old_store
    bpl :+
    sta $C001
:
    ldx #0
@restore_zp:
    lda ZP_BACKUP,x
    sta $00,x
    inx
    bne @restore_zp
    plp
    lda file_error
    beq @ok
    sec
    rts
@ok:
    clc
    rts

file_io:
    jsr MLI
    .byte $C4
    .word info_params
    jcs @done
    lda override
    bne :+
    lda load_address
    sta io_address
    lda load_address+1
    sta io_address+1
:
    jsr MLI
    .byte $C8
    .word open_params
    bcs @done
    lda open_ref
    sta read_ref
    sta write_ref
    sta eof_params+1
    sta close_params+1
    lda io_address
    sta read_addr
    sta write_addr
    lda io_address+1
    sta read_addr+1
    sta write_addr+1
    lda operation
    cmp #2
    beq @write
    jsr MLI
    .byte $D1
    .word eof_params
    bcs @close
    lda eof_params+2
    sta read_size
    lda eof_params+3
    sta read_size+1
    jsr MLI
    .byte $CA
    .word read_params
    bcs @close
    lda player_file
    beq @read_ok
    lda $4EFF
    cmp #'G'
    beq :+
    lda #'P'
:
    sta side
@read_ok:
    lda #0
    bra @close
@write:
    lda player_file
    beq :+
    ; The DOS game leaves the final byte of PLAYER unused. Persist disk
    ; selection with the character in the same ProDOS write.
    lda side
    sta $4EFF
:
    jsr MLI
    .byte $CB
    .word write_params
@close:
    pha
    jsr MLI
    .byte $CC
    .word close_params
    tax
    pla
    bne @done
    txa
@done:
    rts

; Beastie's video code places two pages in the high language-card
; area also used by ProDOS. Keep a second copy and swap it at MLI calls.
preserve_lc:
    bit $C083
    bit $C083
    lda lc_active
    bne @done
    ldx #0
@page:
    lda $E000,x
    sta LC_BACKUP,x
    lda $E100,x
    sta LC_BACKUP+$100,x
    inx
    bne @page
@done:
    rts

activate_lc:
    bit $C08A
    lda #1
    sta lc_active
    rts

swap_lc:
    bit $C08B
    bit $C08B
    ldx #0
@page:
    lda LC_BACKUP,x
    ldy $E000,x
    sta $E000,x
    tya
    sta LC_BACKUP,x
    lda LC_BACKUP+$100,x
    ldy $E100,x
    sta $E100,x
    tya
    sta LC_BACKUP+$100,x
    inx
    bne @page
    bit $C08A
    rts

io_error:
    lda #$80
    sta $C000
    sta $C00C
    bit $C051
    jsr $FE93
    lda file_error
    jsr $FDDA
    lda #$A0
    jsr COUT
    ldx #0
@show:
    lda disk_message,x
    beq @path
    ora #$80
    jsr COUT
    inx
    bra @show
@path:
    ldx #1
@letter:
    lda pathname,x
    ora #$80
    jsr COUT
    cpx pathname
    beq @stop
    inx
    bra @letter
@stop:
    bra @stop

disk_message: .byte 13, "ULTIMA II FILE ERROR ", 0
side: .byte 'B'
old_store: .byte 0
lc_active: .byte 0
operation: .byte 0
override: .byte 0
player_file: .byte 0
file_error: .byte 0
io_address: .word 0
number: .word 0
command: .res 64
pathname: .byte 0, "B/"
    .res 16
info_params: .byte 10
    .word pathname
    .byte 0, 0
load_address: .word 0
    .res 11
open_params: .byte 3
    .word pathname, IOBUF
open_ref: .byte 0
read_params: .byte 4
read_ref: .byte 0
read_addr: .word 0
read_size: .word 0
    .word 0
eof_params: .byte 2, 0
    .word 0
    .byte 0
write_params: .byte 4
write_ref: .byte 0
write_addr: .word 0
write_size: .word 0
    .word 0
close_params: .byte 1, 0
