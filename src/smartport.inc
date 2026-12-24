; Resolve the launch device before Ultima IV or V replaces ProDOS.
; X = 2 * DSSS, Y = DSSS. Both indices include the drive bit.
devadr = $BF10
resolve:
    lda devadr+1,x
    cmp #$C1
    bcc unsupported
    cmp #$C8
    bcs remap
    sta driver_operand+1        ; ordinary slot ROM block driver
    ldy devadr,x
    sty driver_operand
    jmp resume

message: .byte "Use drive 1.",13
unsupported:
    ldx #0
@print:
    lda message,x
    ora #$80
    jsr $FDED
    inx
    cpx #unsupported-message
    bne @print
    jsr $FD0C
    jsr $BF00
    .byte $65
    .word quit_args
    bra unsupported

; Only the two known ProDOS 8 remappers have these table layouts.
; Index by DSSS, while the ProDOS tables are still intact.
remap:
    cmp #$FD
    bne check24
    lda devadr,x
    cmp #$08                    ; ProDOS 2.0.x
    bne unsupported
    php
    sei
    bit $C08B
    lda $FD6E,y
    ldx $FD7D,y
    bra mapped
check24:
    cmp #$FC
    bne unsupported
    lda devadr,x
    cmp #$E6                    ; ProDOS 2.4.x
    bne unsupported
    php
    sei
    bit $C08B
    lda $FD51,y
    ldx $FD60,y
mapped:
    sta dispatch+1
    stx dispatch+2
    lda $D6EF,y
    bit $C082
    plp
    cmp #0
    beq unsupported
    sta unit_operand
    cpx #$C1
    bcc unsupported
    cpx #$C8
    bcs unsupported
    stx slot_entry+2
slot_entry:
    lda $C0FF
    clc
    adc #3                      ; SmartPort entry follows the block entry
    bcs unsupported
    cmp dispatch+1
    bne unsupported
    jsr prepare
    lda #<resident
    sta driver_operand
    lda #>resident
    sta driver_operand+1
    txa
    jmp resume

; U4 must preserve Y for the boot command. U5 needs X for reset.
copy_stub:
    phy
    ldy #stub_end-stub-1
@copy:
    lda stub,y
    sta staging,y
    dey
    bpl @copy
    ply
    rts

; Both games supply a ProDOS block request in $42-$47. A holds the
; unit in IV and the command in V, so take the command from $42.
; Keep the third block byte zero and return firmware carry unchanged.
stub:
    lda $42
    sta resident+(command-stub)
    ldx #4
@param:
    lda $43,x
    sta resident+(params-stub)+1,x
    dex
    bpl @param
dispatch:
    jsr $FFFF
command: .byte 0
    .word resident+(params-stub)
    rts
params: .byte 3,0,0,0,0,0,0
stub_end:
