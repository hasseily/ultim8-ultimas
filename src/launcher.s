.setcpu "65C02"
.macpack longbranch

MLI      = $BF00
HOME     = $FC58
SETVID   = $FE93
KBD      = $C000
KBDSTRB  = $C010
PATH     = $0280
IOBUF    = $1800
SHRPAGE  = $1C00
PTR      = $06
GAME_STAGE = $6000
music_start = $0C00
music_poll = $0C03
music_stop = $0C06
music_select = $0C09
.include "music_size.inc"

.import __CHAIN_LOAD__, __CHAIN_RUN__, __CHAIN_SIZE__
.import __SPLASH_LOAD__, __SPLASH_RUN__, __SPLASH_SIZE__
.import __EDITOR_SIZE__

.segment "CODE"
start:
    cld
    ldx #$FF
    txs
    bit $C082               ; Read the monitor ROM.
    jsr setup_video
    lda #<__SPLASH_LOAD__
    sta PTR
    lda #>__SPLASH_LOAD__
    sta PTR+1
    lda #<__SPLASH_RUN__
    sta PTR+2
    lda #>__SPLASH_RUN__
    sta PTR+3
    ldx #>__SPLASH_SIZE__
    lda #<__SPLASH_SIZE__
    jsr install_code
    jsr load_music_player
    jsr hgr_clear
    jsr show_hgr
    jsr splash
    jsr music_start
main:
    lda #<main_menu
    ldx #>main_menu
    ldy main_selection
    jsr choose_menu
    stx main_selection
    cmp #'1'
    beq ultima1
    cmp #'2'
    jeq ultima2
    cmp #'3'
    jeq ultima3
    cmp #'0'
    beq akalabeth
    cmp #'4'
    beq ultima4
    cmp #'5'
    beq ultima5
    cmp #'X'
    jeq extras
    cmp #'C'
    jeq credits
    bra main

akalabeth:
    lda #<path0
    ldx #>path0
    jmp launch
ultima4:
    lda #<path4
    ldx #>path4
    jmp launch
ultima5:
    lda #<menu5
    ldx #>menu5
    ldy #0
    jsr choose_menu
    cmp #$1B
    beq main
    lda #<path5
    ldx #>path5
    jmp launch

ultima1:
    lda #<menu1
    ldx #>menu1
    ldy #0
    jsr choose_menu
    cmp #$1B
    beq main
    cmp #'1'
    beq @original
    lda #<path1
    ldx #>path1
    jmp launch
@original:
    lda #<path1_original
    ldx #>path1_original
    jmp launch

ultima2:
    lda #<menu2
    ldx #>menu2
    ldy #0
    jsr choose_menu
    cmp #$1B
    jeq main
    cmp #'1'
    beq @rev3
    cmp #'2'
    beq @play
    lda #<path2_dhgr
    ldx #>path2_dhgr
    jmp launch
@rev3:
    lda #<path2_rev3
    ldx #>path2_rev3
    jmp launch
@play:
    lda #<path2
    ldx #>path2
    jmp launch

ultima3:
    jsr choose_ultima3
    bcs main_from_ultima3
    jmp launch
main_from_ultima3:
    jmp main

choose_ultima3:
    lda #<menu3
    ldx #>menu3
    ldy #0
    jsr choose_menu
    cmp #$1B
    beq @back
    cmp #'1'
    bcc @back
    cmp #'6'
    bcs @back
    sec
    sbc #'1'
    asl
    tay
    lda path3_games,y
    ldx path3_games+1,y
    clc
    rts
@back:
    sec
    rts

extras:
    ldy #0
@choose:
    lda #<extras_menu
    ldx #>extras_menu
    jsr choose_menu
    cmp #$1B
    jeq main
    stx extras_selection
    jsr load_extras
    bcs @unavailable
    lda extras_selection
    bne @music
    jsr editor_entry
    bra @back
@music:
    jsr ultima_music
@back:
    ldy extras_selection
    bra @choose
@unavailable:
    lda #<extras_unavailable
    ldx #>extras_unavailable
    jsr screen
    jsr key
    bra @back

load_extras:
    lda #<extras_file
    ldx #>extras_file
    jsr splash_open
    bcs @done
    lda shr_ref
    sta extras_load+1
    jsr MLI
    .byte $CA
    .word extras_load
    php
    jsr splash_close
    plp
    bcs @done
    lda extras_loaded
    cmp #<__EDITOR_SIZE__
    bne @short
    lda extras_loaded+1
    cmp #>__EDITOR_SIZE__
    bne @short
    clc
@done:
    rts
@short:
    sec
    rts

extras_selection: .byte 0
extras_load: .byte 4, 0
    .word extras_overlay, __EDITOR_SIZE__
extras_loaded: .word 0
extras_file: .byte 10, "/U8/EXTRAS"
extras_unavailable: .byte "Could not load Extras.", 13, "Press any key.", 0
credits:
    lda #<credits_text
    ldx #>credits_text
    jsr screen
    jsr key
    jmp main

text_mode:
    jsr setup_video
    bit $C051
    bit $C054
    jsr SETVID
    stz $20
    lda #40
    sta $21
    stz $22
    lda #24
    sta $23
    lda #$FF
    sta $32
    jmp HOME

key:
    jsr music_poll
    lda KBD
    bpl key
    bit KBDSTRB
    and #$7F
    cmp #'a'
    bcc @done
    cmp #'z'+1
    bcs @done
    and #$DF
@done:
    rts

launch:
    sta PTR
    stx PTR+1
    ldy #0
    lda (PTR),y
    tax
@path:
    lda (PTR),y
    sta PATH,y
    iny
    dex
    bpl @path
    jsr music_stop
    ; CHAIN must survive overwriting this system program at $2000.
    lda #<__CHAIN_LOAD__
    sta PTR
    lda #>__CHAIN_LOAD__
    sta PTR+1
    lda #<__CHAIN_RUN__
    sta PTR+2
    lda #>__CHAIN_RUN__
    sta PTR+3
    ldx #>__CHAIN_SIZE__
    lda #<__CHAIN_SIZE__
    jsr install_code
    jmp chain

; Copy X pages and A bytes from PTR to PTR+2.
install_code:
    sta @length+1
    ldy #0
@page:
    cpx #0
    beq @tail
@byte:
    lda (PTR),y
    sta (PTR+2),y
    iny
    bne @byte
    inc PTR+1
    inc PTR+3
    dex
    bra @page
@tail:
@length:
    cpy #0
    beq @enter
    lda (PTR),y
    sta (PTR+2),y
    iny
    bra @tail
@enter:
    rts

.include "hgr.inc"
.include "menu.inc"

.macro pathname label, value
label:
    .byte .strlen(value), value
.endmacro
pathname path0, "/U8/AKALABETH/BASIC.SYSTEM"
pathname path1, "/U8/ULTIMA.I/U1.SYSTEM"
pathname path1_original, "/U8/U1.1981/BASIC.SYSTEM"
pathname path2, "/U8/PRGM/MI.SYSTEM"
pathname path2_rev3, "/U8/U2.REV3/LOADER.SYSTEM"
pathname path2_dhgr, "/U8/U2.DHGR/LOADER.SYSTEM"
pathname path3, "/U8/ULTIMA.III/LOADER.SYSTEM"
pathname path3_egypt, "/U8/U3.EGYPT/LOADER.SYSTEM"
pathname path3_pirate, "/U8/U3.PIRATE/LOADER.SYSTEM"
pathname path3_slavelords, "/U8/U3.SLAVELORDS/LOADER.SYSTEM"
pathname path3_spaceship, "/U8/U3.SPACESHIP/LOADER.SYSTEM"
path3_games:
    .word path3, path3_egypt, path3_pirate, path3_slavelords, path3_spaceship
pathname path4, "/U8/ULTIMA.IV/LOADER.SYSTEM"
pathname path5, "/U8/ULTIMA.V/LOADER.SYSTEM"

.segment "CHAIN"
chain:
    ; The launched system program receives its parent as the default
    ; prefix and its full launch path in the ProDOS $0280 buffer.
    ldy PATH
@slash:
    lda PATH,y
    cmp #'/'
    beq @prefix
    dey
    bne @slash
    jmp chain_failed
@prefix:
    sty chain_prefix
@copy:
    lda PATH,y
    sta chain_prefix,y
    dey
    bne @copy
    jsr MLI
    .byte $C6
    .word chain_prefix_args
    jcs chain_failed
    jsr MLI
    .byte $C8
    .word chain_open
    bcs chain_failed
    lda chain_ref
    sta chain_read_ref
    sta chain_close_ref
    sta chain_eof_ref
    ; Stage the file so the HGR menu stays visible until launch succeeds.
    jsr MLI
    .byte $D1
    .word chain_eof
    bcs @close_error
    lda chain_length+2
    bne @close_error
    lda chain_length+1
    cmp #>(MLI-GAME_STAGE)
    bcs @close_error
    sta chain_request+1
    lda chain_length
    sta chain_request
    ora chain_request+1
    beq @close_error
    jsr MLI
    .byte $CA
    .word chain_read
    php
    jsr MLI
    .byte $CC
    .word chain_close
    plp
    bcs chain_failed
    lda chain_actual
    cmp chain_request
    bne chain_failed
    lda chain_actual+1
    cmp chain_request+1
    bne chain_failed
    jsr text_mode
    ldx #0
@page:
    lda chain_actual+1
    beq @tail
@copy_page:
    jsr copy_game_byte
    inx
    bne @copy_page
    inc copy_game_byte+2
    inc copy_game_byte+5
    dec chain_actual+1
    bra @page
@tail:
    cpx chain_actual
    beq @start
    jsr copy_game_byte
    inx
    bra @tail
@start:
    jmp $2000
@close_error:
    jsr MLI
    .byte $CC
    .word chain_close
chain_failed:
    jsr music_start
    lda #<chain_error
    ldx #>chain_error
    jsr screen
    jsr key
    jmp main
copy_game_byte:
    lda GAME_STAGE,x
    sta $2000,x
    rts
chain_error:
    .byte "Could not load the game.", 13, 13, "Press any key to return.", 0
chain_prefix_args:
    .byte 1
    .word chain_prefix
chain_prefix:
    .res 65, 0
chain_open:
    .byte 3
    .word PATH, IOBUF
chain_ref:
    .byte 0
chain_read:
    .byte 4
chain_read_ref:
    .byte 0
    .word GAME_STAGE
chain_request:
    .word 0
chain_actual:
    .word 0
chain_eof: .byte 2
chain_eof_ref: .byte 0
chain_length: .res 3, 0
chain_close:
    .byte 1
chain_close_ref:
    .byte 0

.segment "SPLASH"
.include "shr.inc"

.segment "EDITOR"
extras_overlay:
.include "editor.inc"
.include "jukebox.inc"
