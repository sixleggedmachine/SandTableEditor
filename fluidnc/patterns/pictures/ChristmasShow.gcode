; ChristmasShow
; Hilbert cleaning pass, vertical comb for a smooth background, then ChristmasTree
; Calls Clean_Hilbert, Comb_Vertical and ChristmasTree on the card
; Table area X 10..850  Y 40..1490 mm, ball 15.85 mm
; Path 307.8 m, about 176 min at F1750
$SD/Run=/Setup.gcode
$SD/Run=/Clean_Hilbert.gcode
G1 X10.000 Y1490.000
G1 X10.000 Y40.000
$SD/Run=/Comb_Vertical.gcode
G1 X850.000 Y1490.000
G1 X10.000 Y1490.000
G1 X10.000 Y40.000
$SD/Run=/pictures/ChristmasTree.gcode
