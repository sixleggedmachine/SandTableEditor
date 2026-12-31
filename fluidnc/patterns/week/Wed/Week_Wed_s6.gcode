; Week_Wed_s6
; Wed: Paisley, for step 6 of the levelling rotation. About 17 h 23 min in all.
; Cleaning first: Hilbert, spiral outward, ending in your bottom-right corner, Hilbert, up/down lines starting at your left
;   wall.
; Then the picture, week/Wed/Week_Wed.gcode, at F350.
; Built with: python tools/make_week.py Wed --hours 17.5
; Table area X 10..850  Y 40..1490 mm, ball 15.85 mm
$SD/Run=/Setup.gcode
$SD/Run=/Clean_Hilbert.gcode
G1 X10.000 Y1490.000
G1 X850.000 Y1490.000
G1 X850.000 Y460.000
$SD/Run=/Level_SP_D.gcode
G1 X10.000 Y1490.000
G1 X10.000 Y40.000
$SD/Run=/Clean_Hilbert.gcode
G1 X10.000 Y1490.000
G1 X10.000 Y40.000
G1 X850.000 Y40.000
$SD/Run=/Level_UD_B.gcode
G1 X10.000 Y40.000
G1 X850.000 Y40.000
G1 X850.000 Y40.000
$SD/Run=/week/Wed/Week_Wed.gcode
