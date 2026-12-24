.setcpu "65C02"

; Enter from U5 at $08C4 after CLOSE. DinkeyDOS will copy $2200-$31FF
; to $D000-$DFFF, replacing ProDOS's unit table and the language card
; bank it needs for its remapped SmartPort driver.
unit_operand = $2564            ; LDA #unit at $D363
driver_operand = $257C          ; JMP driver at $D37B
start = $08DC                  ; set the directory block and start DinkeyDOS
resident = $D3F9                ; unused floppy address-mark search
staging = resident - $D000 + $2200

.org $08C4
    pla                         ; slot alone omits the drive bit
    pla                         ; full ProDOS device from $BF30
    and #$F0
    sta unit_operand
    lsr
    lsr
    lsr
    tax
    lsr
    tay
    jmp resolve
quit_args: .byte 4,0,0,0,0,0,0
    .res start-*, $EA

.org $0920
prepare = copy_stub
resume:
    asl                         ; physical slot for DinkeyDOS reset
    asl
    asl
    asl
    tax
    jmp start

.include "smartport.inc"
    .assert resident+(stub_end-stub) <= $D425, error, "U5 SmartPort stub too large"
    .assert * <= $0A00, error, "U5 loader exceeds one block"
