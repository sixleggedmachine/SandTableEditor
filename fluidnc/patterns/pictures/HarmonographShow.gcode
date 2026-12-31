; HarmonographShow
; Gosper cleaning pass (SpaceFiller_Gosper) as the background, then Harmonograph
; Calls both files on the card
; Table area X 10..850  Y 40..1490 mm, ball 15.85 mm
; Path 182.3 m, about 104 min at F1750
$SD/Run=/Setup.gcode
G1 X10.000 Y40.000
G1 X10.000 Y1490.000
$SD/Run=/SpaceFiller_Gosper.gcode
G1 X78.298 Y1490.000
G1 X10.000 Y1490.000
G1 X10.000 Y40.000
$SD/Run=/pictures/Harmonograph.gcode
