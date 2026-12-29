"""Cell dimensions, one place. Metres, kg, seconds. x runs along the belts, z up. No Isaac imports."""
import numpy as np

# belts
INFEED_Z, INFEED_Y, INFEED_W = .85, .16, .28  # belt top, centre line, width; runs +x
TRAY_BELT_Z, TRAY_Y, TRAY_BELT_W = .78, -.13, .20  # runs -x
BELT_X = (-1.9, 1.9)  # infeed belt, end to end
TRAY_X = (-1.3, 1.9)  # tray belt
INFEED_V, TRAY_V = .40, .03
SPREAD = .16  # parts lie within this width of the infeed belt

# part: sensor housing, one corner cut off
PART = (.060, .040, .016); CUT = .012; PART_MASS = .045
# tray
COLS, ROWS = 4, 2; COL_PITCH, ROW_PITCH = .075, .055
TRAY = (.320, .130, .022); TRAY_MASS = .180; POCKET_DEPTH = .012; CLEAR = .00075; BEVEL = .004
FINGER_W, FINGER_IN = .022, .010  # finger recess beside each pocket's long sides: width along the tray, and how far it goes into an outside wall (it goes right through the middle wall)
FINGER_SILL, FINGER_BEVEL = 0., True  # recess floor above the pocket floor; whether the recess's own side edges are bevelled at the top. FINGER_W = 0 gives a tray without recesses
TRAY_PITCH = .40  # tray to tray on the belt

PICK_Z = INFEED_Z + PART[2]  # cup faces on the part top
PLACE_Z = TRAY_BELT_Z + TRAY[2] - POCKET_DEPTH + PART[2]  # part top when seated


def outline(l=PART[0], w=PART[1], cut=CUT):
    """Part outline seen from above, counter-clockwise, origin at the middle of the rectangle; the cut corner is at +x +y."""
    return np.array([(-l / 2, -w / 2), (l / 2, -w / 2), (l / 2, w / 2 - cut), (l / 2 - cut, w / 2), (-l / 2, w / 2)])


def pockets():
    """Pocket centres in the tray frame, in fill order 1..8. The tray moves -x, so its -x end leads; fill from there, column by column."""
    return [((c - (COLS - 1) / 2) * COL_PITCH, (r - (ROWS - 1) / 2) * ROW_PITCH) for c in range(COLS) for r in range(ROWS)]
