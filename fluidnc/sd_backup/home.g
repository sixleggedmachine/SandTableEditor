$H
; Set new zero
;G10 L20 P0 X0 Y0
G92 X0 Y0

; Move to new zero
G90 G1 X10.000 Y40.000 F1000

F2900

; Go pickup the ball
G1 X850.000
G1 X10.000


;$H
; Move to new zero
;G91 G1 X10.000 Y40.000 F1000
; Set new zero
;G10 L20 P0 X0 Y0
;G92 X0 Y0

; Go pickup the ball
;G1 X840.000 F2900

; Rapid to zero
;G90 G0 X0 Y0
