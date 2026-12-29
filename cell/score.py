"""The rule for "seated", as plain functions on poses, so it can be tested without a simulator.
A pose is ((x, y, z), R) with R the rotation matrix as rows. The tray moves along -x between reads, so the rule leans on what does not change as it moves."""
import math

from cell import layout as L

FLOOR = L.TRAY[2] - L.POCKET_DEPTH  # pocket floor above the tray's underside
HALF_X, HALF_Y = L.TRAY[0] / 2 + .03, L.TRAY[1] / 2 + .03
Z_TOL, TILT_TOL, YAW_TOL, ACROSS_TOL, ALONG_TOL = .0006, 2.5, 3., .0012, .020  # m, deg, deg, m, m
MAX_TRAVEL = .030  # more tray travel than this between the two tray reads and a pocket can no longer be told from its neighbour


def yaw_of(R):
    return math.atan2(R[1][0], R[0][0])


def tilt_of(R):
    return math.degrees(math.acos(max(-1., min(1., R[2][2]))))


def in_tray(pt, Rt, pp):
    """A world point in the tray's frame."""
    d = [pp[i] - pt[i] for i in range(3)]; return [sum(Rt[i][j] * d[i] for i in range(3)) for j in range(3)]


def judge(tray, part, travel=0.):
    """(pocket 1..8 or None, seated the right way?, reason). `tray` is the tray's pose read AFTER the part's; `travel` is how far (m, >= 0) the tray can have
    moved along -x between the part's read and that tray read (the distance between a tray read before the parts and the one after)."""
    (pt, Rt), (pp, Rp) = tray, part; d = in_tray(pt, Rt, pp)
    if abs(d[0] - travel / 2) > HALF_X + travel / 2 or abs(d[1]) > HALF_Y or not -.005 < d[2] < .06:
        return None, False, "not on this tray"
    k = min(range(8), key=lambda i: (L.pockets()[i][0] - (d[0] - travel / 2)) ** 2 + (L.pockets()[i][1] - d[1]) ** 2); px, py = L.pockets()[k]
    dyaw = math.degrees((yaw_of(Rp) - yaw_of(Rt) + math.pi) % (2 * math.pi) - math.pi)
    why = [w for w, bad in (("along", not -ALONG_TOL <= d[0] - px <= ALONG_TOL + travel), ("across", abs(d[1] - py) > ACROSS_TOL), ("height", abs(d[2] - FLOOR) > Z_TOL), ("tilt", tilt_of(Rp) > TILT_TOL), ("yaw", abs(dyaw) > YAW_TOL)) if bad]
    return k + 1, not why, ",".join(why) or "seated"


def tray_state(tray, parts, travel=0.):
    """What a tray holds: ({pocket: part name} for seated parts, [(part name, pocket, reason)] for parts lying on it but not seated). parts: {name: pose}."""
    got, loose = {}, []
    for name, pose in parts.items():
        k, ok, why = judge(tray, pose, travel)
        if why != "not on this tray":
            (got.__setitem__(k, name) if ok else loose.append((name, k, why)))
    return got, loose


def complete(got):
    return sorted(got) == list(range(1, 9))


def in_order(got):
    """The order rule as a state: the filled pockets are exactly 1..k."""
    return sorted(got) == list(range(1, len(got) + 1))
