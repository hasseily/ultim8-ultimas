; Appletini's slot-7 LINTXT v1.0 capture interface. The loader runs in
; MAIN $1000 so the two SHR fields can occupy $2000-$9FFF in both banks.
LTO_INDEX  = $C0F0
LTO_INC    = $C0F2
LTO_CMD    = $C0F3
LTO_STATUS = $C0F4
BROOKS_PALETTE = $A000
BROOKS_END = BROOKS_PALETTE + 200 * 32
LAUNCHER_PAGES = $1C
AUX_RESTORE = $0100         ; Main stack page, below the live stack.

.assert __SPLASH_LOAD__ + __SPLASH_SIZE__ <= $2000 + LAUNCHER_PAGES * $100, lderror, "Splash exceeds launcher backup"
.assert __CHAIN_LOAD__ + __CHAIN_SIZE__ <= $2000 + LAUNCHER_PAGES * $100, lderror, "Chain exceeds launcher backup"

detect_lintxt:
    lda $C015              ; Preserve INTCXROM.
    pha
    sta $C006
    ldx #7
@id:
    lda $C7B0,x
    cmp lintxt_id,x
    bne @absent
    dex
    bpl @id
    ; A copied slot ROM may be present without the live device.
    ldx #7
@live:
    lda $C0F8,x
    cmp lintxt_id,x
    bne @compatible
    dex
    bpl @live
    inc has_brooks
@compatible:
    ; A recognized card ROM is enough for standard SHR.
    sec
    bra @restore
@absent:
    clc
@restore:
    pla
    bpl :+
    sta $C007
:
    rts

show_brooks:
    lda #<brooks_path
    ldx #>brooks_path
    jsr splash_open
    jcs @return
    lda #$41               ; Keep the blank HGR page during the AUX field load.
    sta $C029
    jsr backup_launcher
    jsr lintxt_release
    jcs @close
    lda #1
    ldx #$20
    ldy #$A0
    jsr splash_load        ; AUX field. $9DF8 arms the wide MAIN capture.
    bcs @close
    lda #0
    jsr set_brooks_magic
    lda #$C1               ; The AUX standard palette is black. Keep MAIN's
    sta $C029              ; incoming SHR bytes off the legacy HGR display.
    jsr load_palette       ; Stage the AUX palette in MAIN $A000.
    bcs @close
    lda #1
    jsr lintxt_arm
    bcs @close
    php
    sei
    sta $C005
    jsr publish_palette
    sta $C004
    plp
    jsr lintxt_finish
    bcs @close
    lda #0
    ldx #$20
    ldy #$A0
    jsr splash_load        ; MAIN field, written with the wide capture active.
    bcs @close
    jsr load_palette       ; Separate per-line palettes for the second field.
    bcs @close
    jsr splash_close
    bcs @failed
    lda #0
    jsr lintxt_arm
    bcs @failed
    jsr publish_palette
    jsr lintxt_finish
    bcs @failed
    lda #1
    jsr set_brooks_magic   ; Publish interlace after both fields and palettes.
    jsr splash_key
    clc
    bra @restore
@close:
    jsr splash_close
@failed:
    sec
@restore:
    php
    sei
    sta $C005
    lda #0
    ldx #7
@clear:
    sta $9DF8,x            ; Clear the extension and narrow MAIN capture.
    dex
    bpl @clear
    sta $C004
    jsr restore_launcher
    jsr hgr_clear
    lda #$01
    sta $C029
    plp
@return:
    rts

load_palette:
    lda #0
    ldx #>BROOKS_PALETTE
    ldy #>BROOKS_END
    jmp splash_load

; Leave $9DF8 set during loading so vTW still posts the complete MAIN field
; while the renderer uses the blank standard palette.
set_brooks_magic:
    php
    sei
    sta $C005
    tax
    ldy #3
@byte:
    lda #0
    cpx #0
    beq :+
    lda brooks_magic,y
:
    sta $9DFC,y
    dey
    bpl @byte
    sta $C004
    plp
    rts

; Replay the staged palette as CPU stores with the selected capture armed.
; RAMRD is MAIN in either case, and neither MLI nor the ROM is called here.
publish_palette:
    stz PTR
    lda #>BROOKS_PALETTE
    sta PTR+1
    ldy #0
@byte:
    lda (PTR),y
    sta (PTR),y
    iny
    bne @byte
    inc PTR+1
    lda PTR+1
    cmp #>BROOKS_END
    bne @byte
    rts

; The logo/menus and game launcher stay in MAIN $2000 for normal operation.
; Save the entire launcher region to AUX $0400-$1FFF while MAIN is a field.
backup_launcher:
    php
    sei
    stz PTR
    stz PTR+2
    lda #$20
    sta PTR+1
    lda #$04
    sta PTR+3
    sta $C005
    ldx #LAUNCHER_PAGES
    ldy #0
@byte:
    lda (PTR),y
    sta (PTR+2),y
    iny
    bne @byte
    inc PTR+1
    inc PTR+3
    dex
    bne @byte
    sta $C004
    plp
    rts

restore_launcher:
    ldx #aux_copy_end-aux_copy-1
@install:
    lda aux_copy,x
    sta AUX_RESTORE,x
    dex
    bpl @install
    jmp AUX_RESTORE

; RAMRD also selects AUX instructions above $0200. Run this loop below
; that boundary, with IRQs masked and the stack still in MAIN.
aux_copy:
    .org AUX_RESTORE
    sta $C003
    ldy #LAUNCHER_PAGES
    ldx #0
@read:
    lda $0400,x
@write:
    sta $2000,x
    inx
    bne @read
    inc @read+2
    inc @write+2
    dey
    bne @read
    sta $C002
    rts
    .reloc
aux_copy_end:

lintxt_arm:
    sta lintxt_config+2    ; 0 MAIN, 1 AUX.
    jsr lintxt_wait
    bcs @fail
    stz LTO_INDEX
    ldx #0
@config:
    lda lintxt_config,x
    sta LTO_INC
    inx
    cpx #10
    bne @config
    lda #1
    sta LTO_CMD
    jsr lintxt_wait
    bcs @fail
    and #$63               ; Require ARMED, with no error or visible overlay.
    cmp #$02
    bne @fail
    clc
    rts
@fail:
    jsr lintxt_release
    sec
    rts

lintxt_finish:
    jsr lintxt_release
    bcs @done
    and #$60               ; Check for lost writes or a configuration error.
    beq @done
    sec
@done:
    rts

lintxt_release:
    jsr lintxt_wait
    bcs @done
    stz LTO_CMD            ; OFF drains writes and disarms the capture window.
    jsr lintxt_wait
    bcs @done
    bit #$03
    beq @done
    sec
@done:
    rts

lintxt_wait:
    ldx #0
    ldy #0
@poll:
    lda LTO_STATUS
    bit #$90               ; BUSY or FRAME_PENDING.
    beq @ready
    dex
    bne @poll
    dey
    bne @poll
    sec                    ; Fall back if the device stops responding.
    rts
@ready:
    clc
    rts

has_brooks: .byte 0
brooks_path: .byte 14, "/U8/TITLE.3200"
brooks_magic: .byte $B3, $B2, $B0, $B0
lintxt_id: .byte "LINTXT", $4C, $10
lintxt_config:
    .word BROOKS_PALETTE
    .byte 0, 80, 40        ; Capture 2 * 80 * 40 = 6400 bytes.
    .word 0, 0
    .byte $11
