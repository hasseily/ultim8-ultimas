.setcpu "65C02"

; U4 saved the complete ProDOS device at $0AAF before looking up its
; directory. The copy loop at $08A2 will relocate $09F2-$0AF1 to $BF00.
unit_operand = $0AAF            ; LDA #unit at $BFBC
driver_operand = $0AB3          ; JMP driver at $BFC0
resume = $08A2
resident = $BFC3                ; tail of the page after the block driver
staging = resident

.org $088E
    pla                         ; discard the slot-only index
    lda unit_operand
    and #$F0
    sta unit_operand
    lsr
    lsr
    lsr
    tax
    lsr
    tay
    jmp resolve
    .res resume-*, $EA

.org $0DD0                      ; after the directory buffer at $0BD0-$0DCF
prepare:
    ; Copy the stub only after the original loop has finished writing
    ; $BF00-$BFFF. Interpose on the JSR $B9AD immediately after the loop.
    lda #<install
    sta $08C0
    lda #>install
    sta $08C1
    rts
install:
    jsr copy_stub
    jmp $B9AD
quit_args: .byte 4,0,0,0,0,0,0

.include "smartport.inc"
    .assert resident+(stub_end-stub) <= $C000, error, "U4 SmartPort stub too large"
    .assert * <= $1000, error, "U4 loader exceeds four blocks"
