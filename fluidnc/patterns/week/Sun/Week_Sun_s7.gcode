; Week_Sun_s7
; Sun: Lace, for step 7 of the levelling rotation. About 17 h 22 min in all.
; Cleaning first: Hilbert, diagonal lines starting in your top-right corner, Hilbert, left/right lines starting at the top.
; Then the picture, week/Sun/Week_Sun.gcode, at F295.
; Built with: python tools/make_week.py Sun --hours 17.5
; Table area X 10..850  Y 40..1490 mm, ball 15.85 mm
$SD/Run=/Setup.gcode
$SD/Run=/Clean_Hilbert.gcode
G1 X10.000 Y1490.000
G1 X10.000 Y40.000
$SD/Run=/Level_DG_A.gcode
G1 X850.000 Y1490.000
G1 X10.000 Y1490.000
G1 X10.000 Y40.000
$SD/Run=/Clean_Hilbert.gcode
G1 X10.000 Y1490.000
G1 X10.000 Y40.000
G1 X850.000 Y40.000
$SD/Run=/Level_LR_B.gcode
G1 X850.000 Y1490.000
G1 X850.000 Y40.000
G1 X850.000 Y40.000
$SD/Run=/week/Sun/Week_Sun.gcode
