; home.g - runs after every boot or reset (after_reset macro in the config)
$H
G90 G21 G54
; Clear any temporary offset so pattern coordinates equal machine coordinates
G92.1
; Go to the start corner of the pattern area
G1 X10 Y40 F1000
; Homing takes the magnet to X0 Y0, outside the pattern area, and can leave the
; ball behind along the Y40 wall. Sweep that wall and back to pick it up.
G1 X850 F2900
G1 X10
