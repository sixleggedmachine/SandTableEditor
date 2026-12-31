; Week_Wed_s2
; Wed: Paisley, for step 2 of the levelling rotation. About 17 h 22 min in all.
; Cleaning first: Hilbert, spiral outward, ending in your top-left corner, Hilbert, up/down lines starting at your left wall.
; Then the picture, week/Wed/Week_Wed.gcode, at F350.
; Built with: python tools/make_week.py Wed --hours 17.5
; Table area X 10..850  Y 40..1490 mm, ball 15.85 mm
$SD/Run=/Setup.gcode
$SD/Run=/Clean_Hilbert.gcode
G1 X10.000 Y1490.000
G1 X10.000 Y1070.000
$SD/Run=/Level_SP_B.gcode
G1 X850.000 Y40.000
G1 X10.000 Y40.000
$SD/Run=/Clean_Hilbert.gcode
G1 X10.000 Y1490.000
G1 X850.000 Y1490.000
$SD/Run=/Level_UD_C.gcode
G1 X10.000 Y1490.000
G1 X10.000 Y40.000
G1 X850.000 Y40.000
G1 X850.000 Y40.000
$SD/Run=/week/Wed/Week_Wed.gcode
