; GuillocheShow
; Hilbert cleaning pass as the background, then Guilloche (calls both files on the card)
; Table area X 10..850  Y 40..1490 mm, ball 15.85 mm
; Path 154.3 m, about 88 min at F1750
$SD/Run=/Setup.gcode
$SD/Run=/Clean_Hilbert.gcode
G1 X10.000 Y1490.000
G1 X10.000 Y40.000
$SD/Run=/pictures/Guilloche.gcode
