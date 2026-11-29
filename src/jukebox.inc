; The jukebox shares the Extras overlay and the editor's idle zero page.
JB_RECORD = $10
SONGS_PER_PAGE = 6

ultima_music:
    jsr music_stop
    stz jb_game_selection
@games:
    lda #<jukebox_heading
    sta jb_heading
    lda #>jukebox_heading
    sta jb_heading+1
    lda #<jukebox_games
    sta JB_RECORD
    lda #>jukebox_games
    sta JB_RECORD+1
    stz jb_row_count
@game:
    lda jb_row_count
    clc
    adc #'1'
    ldy #3                      ; Game descriptor: count, tracks, title, native flag.
    jsr jb_add_record_title
    lda #6
    jsr jb_advance
    lda jb_row_count
    cmp #jukebox_game_count
    bcc @game
    ldy jb_game_selection
    jsr jb_choose
    cmp #$1B
    beq @exit
    stx jb_game_selection
    txa
    asl
    clc
    adc jb_game_selection
    asl
    tax
    lda jukebox_games,x
    sta jb_track_count
    lda jukebox_games+1,x
    sta jb_tracks
    lda jukebox_games+2,x
    sta jb_tracks+1
    lda jukebox_games+3,x
    sta jb_heading
    lda jukebox_games+4,x
    sta jb_heading+1
    lda jukebox_games+5,x
    sta jb_native
    jsr jb_songs
    bra @games
@exit:
    jsr music_stop
    jmp music_start             ; Restore the launcher theme.

jb_songs:
    stz jb_first
@page:
    stz jb_selection
@refresh:
    stz jb_row_count
    lda jb_first
    sta jb_next
    jsr jb_track_ptr
@track:
    lda jb_row_count
    clc
    adc #'1'
    ldy #0                      ; Track record: title, path.
    jsr jb_add_record_title
    lda #4
    jsr jb_advance
    inc jb_next
    lda jb_next
    cmp jb_track_count
    bcs @navigation
    lda jb_row_count
    cmp #SONGS_PER_PAGE
    bcc @track
@navigation:
    lda jb_first
    beq @next
    lda #'P'
    ldx #<jb_previous
    ldy #>jb_previous
    jsr jb_add_row
@next:
    lda jb_next
    cmp jb_track_count
    bcs @choose
    lda #'N'
    ldx #<jb_next_page
    ldy #>jb_next_page
    jsr jb_add_row
@choose:
    ldy jb_selection
    jsr jb_choose
    cmp #$1B
    beq @back
    cmp #'N'
    bne @check_previous
    lda jb_next
    sta jb_first
    bra @page
@check_previous:
    cmp #'P'
    bne @play
    lda jb_first
    sec
    sbc #SONGS_PER_PAGE
    sta jb_first
    bra @page
@play:
    stx jb_selection
    txa
    clc
    adc jb_first
    jsr jb_play
    jmp @refresh
@back:
    rts

; Set JB_RECORD to the four-byte track record at index A.
jb_track_ptr:
    stz JB_RECORD+1
    asl
    rol JB_RECORD+1
    asl
    rol JB_RECORD+1
    clc
    adc jb_tracks
    sta JB_RECORD
    lda JB_RECORD+1
    adc jb_tracks+1
    sta JB_RECORD+1
    rts

jb_advance:
    clc
    adc JB_RECORD
    sta JB_RECORD
    bcc :+
    inc JB_RECORD+1
:
    rts

; Add a menu row with shortcut A. Y points to the title field in JB_RECORD.
jb_add_record_title:
    pha
    lda (JB_RECORD),y
    tax
    iny
    lda (JB_RECORD),y
    tay
    pla
jb_add_row:
    pha
    phx
    lda jb_row_count
    asl
    asl
    tax
    pla
    sta jb_rows+2,x
    tya
    sta jb_rows+3,x
    pla
    sta jb_rows,x
    lda #12                     ; Eight rows fit above the footer.
    sta jb_rows+1,x
    inc jb_row_count
    rts

jb_choose:
    lda #<jb_menu
    ldx #>jb_menu
    jmp choose_menu

jb_play:
    jsr jb_track_ptr
    ldy #0
    lda (JB_RECORD),y
    sta jb_title
    iny
    lda (JB_RECORD),y
    sta jb_title+1
    iny
    lda (JB_RECORD),y
    pha
    iny
    lda (JB_RECORD),y
    tax
    pla
    ldy jb_native
    jsr music_select
    beq @playing
    cmp #3
    beq @phasor
    cmp #1
    bne @unavailable
    lda #<jb_no_card
    ldx #>jb_no_card
    bra @notice
@phasor:
    lda #<jb_phasor_only
    ldx #>jb_phasor_only
    bra @notice
@unavailable:
    lda #<jb_load_error
    ldx #>jb_load_error
    bra @notice
@playing:
    lda #<jb_now_playing
    ldx #>jb_now_playing
    jsr screen
    lda jb_heading
    ldx jb_heading+1
    jsr print
    lda #13
    jsr hgr_char
    lda jb_title
    ldx jb_title+1
    jsr print
    bra @prompt
@notice:
    jsr screen
@prompt:
    lda #<jb_return
    ldx #>jb_return
    jsr print
    jmp key

jb_menu:
jb_heading: .word 0
    .word jb_rows
jb_row_count: .byte 0
    .byte 76
jb_rows: .res MENU_MAX_ROWS*4, 0
jb_game_selection: .byte 0
jb_selection: .byte 0
jb_first: .byte 0
jb_next: .byte 0
jb_track_count: .byte 0
jb_native: .byte 0
jb_tracks: .word 0
jb_title: .word 0
jukebox_heading: .byte "Ultima Music", 13, "Mockingboard / Phasor", 0
jb_previous: .asciiz "Previous page"
jb_next_page: .asciiz "Next page"
jb_now_playing: .byte "Now playing", 13, 13, 0
jb_no_card: .byte "No sound card detected.", 13, "Use a stereo Mockingboard or Phasor.", 0
jb_phasor_only: .byte "This version requires a Phasor.", 13, "Select Ultima V (Mockingboard)", 13, "for stereo Mockingboard playback.", 0
jb_load_error: .asciiz "Could not load the song."
jb_return: .byte 13, 13, "Press any key for the song list.", 0

.include "jukebox_tracks.inc"
.assert jukebox_game_count > 0 .and jukebox_game_count <= MENU_MAX_ROWS, error, "Invalid jukebox game count"
.assert SONGS_PER_PAGE+2 <= MENU_MAX_ROWS, error, "Too many song rows"
