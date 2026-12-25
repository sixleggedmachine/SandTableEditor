; Push_Right_Strip
; Special pass for the deep sand along the X-min wall (viewer's right). Lines parallel
; to the wall at X = 66, 48, 30, 12 mm, stepping toward the wall,
; each driven out and back at F800. Stops 90 mm short of the Y-max corner.
; UNBALANCED on purpose. Watch it: the ball may lose the magnet in deep sand.
; Table area X 10..850  Y 40..1490 mm, ball 15.85 mm
; Path 11.0 m, about 6 min at F1750
$SD/Run=/Setup.gcode
G1 X66.000 Y40.000
G1 F800
G1 X66.000 Y1400.000
G1 X66.000 Y40.000
G1 X48.000 Y40.000
G1 X48.000 Y1400.000
G1 X48.000 Y40.000
G1 X30.000 Y40.000
G1 X30.000 Y1400.000
G1 X30.000 Y40.000
G1 X12.000 Y40.000
G1 X12.000 Y1400.000
G1 X12.000 Y40.000
G1 X126.000 Y40.000
G1 F1750
