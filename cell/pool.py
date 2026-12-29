"""The pool of parts and trays: their names and where each waits on the floor beside the cell until it is fed."""
N_PARTS, N_TRAYS = 96, 10
FEED_X, TRAY_FEED_X, EXIT_X = -1.85, 1.75, -1.00  # where parts and trays are set on their belts; where a tray is judged
PARTS_PER_MIN, TRAY_PERIOD_S, MIN_GAP_S = 52., 0.40 / 0.03, 0.3


def parts(n=N_PARTS):
    return [f"p{i:02d}" for i in range(n)]


def trays(n=N_TRAYS):
    return [f"t{i}" for i in range(n)]


def park(name):
    i = int(name[1:])
    # behind the back wall, out of every camera's view
    return (round(-1.0 + (i % 16) * .09, 3), round(-5.0 - (i // 16) * .07, 3), .002) if name[0] == "p" else (round(-1.0 + (i % 5) * .36, 3), round(-5.8 - (i // 5) * .16, 3), .002)
