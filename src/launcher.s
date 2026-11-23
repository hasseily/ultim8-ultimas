.setcpu "65C02"
.macpack longbranch

MLI      = $BF00
HOME     = $FC58
COUT     = $FDED
SETVID   = $FE93
KBD      = $C000
KBDSTRB  = $C010
PATH     = $0280
IOBUF    = $1800
SHRPAGE  = $1C00
PTR      = $06

.import __CHAIN_LOAD__, __CHAIN_RUN__, __CHAIN_SIZE__

.segment "CODE"
start:
    cld
    ldx #$FF
    txs
    bit $C082               ; Read the monitor ROM.
    jsr text_mode
    jsr splash
main:
    lda #<main_menu
    ldx #>main_menu
    jsr screen
@key:
    jsr key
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
    bra @key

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
    jsr screen
@key:
    jsr key
    cmp #$1B
    beq main
    cmp #'1'
    bne @key
    lda #<path5
    ldx #>path5
    jmp launch

ultima1:
    lda #<menu1
    ldx #>menu1
    jsr screen
@key:
    jsr key
    cmp #$1B
    beq main
    cmp #'1'
    beq @original
    cmp #'2'
    bne @key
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
    jsr screen
@key:
    jsr key
    cmp #$1B
    jeq main
    cmp #'1'
    beq @rev3
    cmp #'2'
    beq @play
    cmp #'3'
    bne @key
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
    jsr screen
@key:
    jsr key
    cmp #$1B
    beq @back
    cmp #'1'
    bcc @key
    cmp #'6'
    bcs @key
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
    lda #<extras_menu
    ldx #>extras_menu
    jsr screen
@key:
    jsr key
    cmp #$1B
    beq @back
    cmp #'2'
    jeq edit_ultima2
    cmp #'3'
    jeq edit_ultima3_select
    bra @key
@back:
    jmp main
credits:
    lda #<credits_text
    ldx #>credits_text
    jsr screen
    jsr key
    jmp main

text_mode:
    sta $C000               ; 80STORE off, main memory, 40 columns.
    sta $C002
    sta $C004
    sta $C008
    sta $C00C
    sta $C00E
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

screen:
    pha
    phx
    jsr HOME
    plx
    pla
print:
    sta PTR
    stx PTR+1
    ldy #0
@next:
    lda (PTR),y
    beq @done
    ora #$80
    phy
    jsr COUT
    ply
    iny
    bne @next
    inc PTR+1
    bra @next
@done:
    rts

key:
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
    cpy #<__CHAIN_SIZE__
    beq @enter
    lda (PTR),y
    sta (PTR+2),y
    iny
    bra @tail
@enter:
    jsr HOME
    jmp chain

.include "shr.inc"
.include "editor.inc"

main_menu:
    .byte 13, "            ULTIM8 ULTIMAS", 13, "        THE APPLE II COLLECTION", 13, 13
    .byte "  0  Akalabeth", 13
    .byte "  1  Ultima I", 13
    .byte "  2  Ultima II", 13
    .byte "  3  Ultima III: Exodus", 13
    .byte "  4  Ultima IV: Quest of the Avatar", 13
    .byte "  5  Ultima V: Warriors of Destiny", 13
    .byte 13, "  X  Extras", 13, "  C  Credits", 0
menu1:
    .byte 13, "  ULTIMA I", 13, 13, "  1  Original (1981)", 13
    .byte "  2  The Beginning (1986)", 13, 13, "  Esc  Back", 0
menu2:
    .byte 13, "  ULTIMA II", 13, 13, "  1  Revision 3 (1982)", 13
    .byte "  2  Trilogy (1989)", 13
    .byte "  3  Beastie DHGR", 13, 13, "  Esc  Back", 0
menu3:
    .byte 13, "  ULTIMA III", 13, 13, "  1  Exodus", 13
    .byte "  2  Ultimore: Egypt", 13
    .byte "  3  Ultimore: Pirate World", 13
    .byte "  4  Ultimore: Slavelords", 13
    .byte "  5  Ultimore: Spaceship Crash", 13
    .byte 13, "  Esc  Back", 0
menu5:
    .byte 13, "  ULTIMA V", 13, 13, "  1  Warriors of Destiny (12-Apr-1988)", 13
    .byte 13, "  Esc  Back", 0
extras_menu:
    .byte 13, "  EXTRAS", 13, 13, "  2  Ultima II Trilogy character editor", 13
    .byte "  3  Ultima III party editor", 13, 13, "  Esc  Back", 0
credits_text:
    .byte 13, "  CREDITS", 13, 13
    .byte "  Richard Garriott and Origin Systems", 13, "    Ultima games", 13
    .byte "  4AM", 13, "    Disk preservation and Total Replay", 13
    .byte "  qkumba", 13, "    ProDOS ports and Appletini probe", 13
    .byte "  Alex Lee", 13, "    8-bit Games collection", 13
    .byte "  Beastie", 13, "    Ultima II DHGR edition", 13, 13
    .byte "  Press any key to return.", 0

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
    bra chain_failed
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
    bcs chain_failed
    jsr MLI
    .byte $C8
    .word chain_open
    bcs chain_failed
    lda chain_ref
    sta chain_read_ref
    sta chain_close_ref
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
    ora chain_actual+1
    beq chain_failed
    jmp $2000
chain_failed:
    ldy #0
@message:
    lda chain_error,y
    beq @stop
    ora #$80
    phy
    jsr COUT
    ply
    iny
    bne @message
@stop:
    bra @stop
chain_error:
    .byte 13, "Cannot load game. Reboot to try again.", 0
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
    .word $2000, $9F00
chain_actual:
    .word 0
chain_close:
    .byte 1
chain_close_ref:
    .byte 0
