"""90 second edit, in seconds. Each pair maps programme time to a capture timestamp."""
from bisect import bisect_right

from device import View
from graphics import ease, interval, mix

FPS = 60
DURATION = 90
BPM = 86  # Ruskerdax, Scaling Up
PAIR_IN = 32 * 60 / BPM
WALL_IN = 38 * 60 / BPM
ENDCARD = 124 * 60 / BPM - .14

# Camera moves, typing and music all use the same programme clock. Splitting a take
# into contiguous sections lets us cut out waits without speeding up the UI around them.
SHOTS = [
    ('order', [(0, 0), (3.77, 1.96), (4.19, 2.44), (4.71, 2.96), (5.60, 4.22),
               (5.95, 4.91), (6.43, 5.43), (7.13, 6.70), (7.60, 6.94)]),
    # Skip the black loading frames emitted by Android's photo picker.
    ('order', [(7.60, 7.12), (10.48, 10.64), (11.52, 11.89)]),
    ('order', [(11.52, 12.03), (11.88, 12.27), (12.56, 13.35),
               (13.13, 13.92), (13.96, 15.63), (14.42, 16.20), (15.35, 17.60)]),
    ('order', [(15.35, 24.37), (17.15, 26.30), (17.45, 26.59), (17.98, 27.12), (19.19, 28.01)]),
    ('recorded-items', [(19.19, 1.26), (19.55, 1.72), (20.10, 2.33), (21.14, 4.50)]),
    ('recorded-items', [(21.14, 10.29), (22.08, 10.65), (PAIR_IN, 10.79)]),
    ('recorded-items', [(PAIR_IN, 11.21), (23.55, 12.51), (WALL_IN, 14.18)]),

    # Back on the handset. The first swipe in 'open' finishes returning to the top of the wall.
    ('wall', [(WALL_IN, .10), (27.21, 1.81), (28.13, 2.75), (28.61, 3.62), (29.50, 4.57),
              (30.00, 5.69), (30.98, 6.78), (31.14, 7.37)]),
    ('open', [(31.14, 1.27), (31.65, 1.96), (32.10, 3.12), (32.68, 3.74),
              (33.49, 5.17), (33.83, 5.68)]),
    ('name', [(33.83, .65), (34, 1.07), (34.26, 2.54), (34.50, 3.38), (34.70, 3.82),
              (34.88, 4.17), (35.13, 4.96), (35.39, 5.98), (35.58, 6.46), (36.05, 7.50)]),
    ('price', [(36.05, .51), (36.28, .95), (36.52, 1.63), (36.78, 2.30), (37, 2.72),
               (37.50, 3.25), (37.90, 3.68), (38.40, 4.55), (39.44, 5.59),
               (41.16, 7.18), (41.86, 7.87), (42.20, 8.65)]),
    ('save', [(42.20, .55), (42.94, 1.66), (43.49, 2.65), (43.89, 3.14),
              (44.31, 4.62), (44.86, 5.28), (45.35, 6.36), (45.81, 6.90),
              (47.10, 9.55), (47.76, 10.47)]),
    ('brand', [(47.76, .74), (48.52, 1.72), (49.30, 2.67)]),
    ('detail', [(49.30, .67), (49.90, 1.32), (51.30, 3.19), (51.85, 3.77), (53.37, 5.76),
                (53.91, 6.31), (56.51, 8.68), (57.52, 9.71), (59.30, 11.74),
                (60.10, 12.66), (60.56, 14.43), (61, 14.95)]),

    ('plan', [(61, 9.62), (61.4, 10.48), (62.91, 11.95)]),
    ('plan', [(62.91, 3.04), (64.18, 4.1), (64.89, 4.81), (66.25, 6.41), (66.89, 7.12),
              (67.31, 8.78), (67.75, 9.25)]),
    ('detail', [(67.75, 16.65), (68.03, 16.99), (68.99, 18.04)]),
    ('summary', [(68.99, 4.31), (69.42, 4.95), (71.16, 6.88), (71.80, 7.78)]),
    ('stats', [(71.80, 10.25), (72.22, 10.75), (72.75, 11.29),
               (73.6, 12.55), (74.18, 13.22)]),
    ('summary', [(74.18, 8.13), (75.15, 9.22), (75.50, 10.52), (76.31, 11.47),
                 (77.44, 12.89)]),
    ('summary', [(77.44, 15.31), (78.14, 16.03), (78.57, 16.64)]),
    ('theme', [(78.57, 2.12), (78.99, 2.62), (79.43, 3.18)]),
    ('palette', [(79.43, .58), (79.89, 1.43), (80.59, 3.32), (81.28, 3.80),
                 (81.98, 5.24), (82.68, 6.41), (83.13, 7.18), (83.36, 10.77), (83.70, 11.16)]),
    ('plan', [(83.70, 13.92), (84.08, 14.42), (84.81, 15.28), (ENDCARD, 15.60)]),
]

# Tap coordinates in the device's logical 1200 × 2670 frame. A touch becomes visible
# just before the app responds. These times also drive the sampled interface sounds.
TAPS = [
    (4.13, 968, 2200, 'pop'), (5.86, 276, 698, 'accent'),
    (7.31, 180, 864, 'tap'), (10.44, 611, 2472, 'choose'),
    (11.46, 91, 183, 'tap'), (12.50, 971, 2455, 'accent'),
    (13.90, 742, 164, 'tap'), (19.49, 559, 574, 'tap'),
    (22.06, 280, 918, 'choose'), (32.04, 965, 2260, 'pop'),
    (33.43, 310, 1204, 'tap'), (38.34, 575, 2004, 'accent'),
    (39.38, 990, 2248, 'accent'), (41.10, 922, 955, 'button'),
    (42.88, 315, 2300, 'choose'), (45.29, 589, 2551, 'accent'),
    (47.04, 764, 662, 'pop'), (48.46, 458, 2005, 'accent'),
    (49.84, 173, 939, 'choose'), (51.24, 768, 2534, 'accent'),
    (53.29, 299, 1198, 'pop'), (61.34, 411, 218, 'switch'),
    (64.12, 433, 968, 'pop'), (67.25, 185, 218, 'switch'),
    (67.97, 736, 2528, 'accent'), (69.36, 859, 1650, 'choose'),
    (71.10, 859, 1650, 'tap'), (72.16, 981, 1194, 'switch'),
    (73.54, 780, 1194, 'switch'), (78.06, 993, 2529, 'accent'),
    (78.93, 405, 1256, 'pop'), (79.84, 493, 1102, 'accent'),
    (80.54, 824, 1103, 'choose'), (81.23, 665, 1104, 'accent'),
    (81.93, 986, 1102, 'choose'), (82.63, 330, 1103, 'accent'),
    (84.02, 461, 1524, 'pop'),
]
KEYS = (34, 34.26, 34.50, 34.70, 34.88, 35.13, 35.39, 35.58, 36.28, 36.52, 36.78, 37)


def media(t):
    for name, knots in SHOTS:
        if t < knots[-1][0]:
            for (a, u), (b, v) in zip(knots, knots[1:]):
                if t < b:
                    return name, mix(u, v, interval(t, a, b))
    return None, 0.


# Lock the camera to a single horizontal axis per chapter. Each entry is the start
# of a move, its duration (zero for an editorial cut) and the final framing.
RIGHT = 1352
LEFT = 539
HOME = View(RIGHT, 425)
WALL = View(LEFT, 425)
PAIR = View(1536, 428)
CAMERA = [
    (0, 0, View(1390, 624, 1195, 1.6, -15, -1.5)),
    (0, 1.77, HOME),
    (4.28, 1.12, View(RIGHT, 805, 699)),
    (7.60, 0, View(RIGHT, 790, 1118)),
    (9.29, 1.07, HOME),
    (14.26, 1.13, View(RIGHT, 724, 1880)),
    (19.19, 0, HOME),
    (PAIR_IN, 0, View(1012, 428)),
    (WALL_IN, 0, View(LEFT, 556, 1090)),
    (30.14, 1.23, WALL),
    (32.61, 1.09, View(LEFT, 881, 1020)),
    (37.40, .94, View(LEFT, 650, 1724)),
    (41.31, .82, View(LEFT, 745, 1889)),
    (43.43, .94, WALL),
    (46.74, 0, View(LEFT, 577, 1634)),
    (51.98, 0, View(LEFT, 620, 945)),
    (54.12, 1.22, View(LEFT, 722, 1222)),
    (56.53, .98, View(LEFT, 713, 1831)),
    (59.26, 1.06, WALL),
    (61, 0, View(RIGHT, 658, 874)),
    (64.13, 1.04, View(RIGHT, 593, 1662)),
    (66.25, .93, HOME),
    (68.36, 1.03, View(RIGHT, 805, 1650)),
    (74.08, 1.08, View(RIGHT, 715, 1550)),
    (77.44, 0, HOME),
    (79.12, .72, View(RIGHT, 823, 924)),
    (82.96, .82, View(RIGHT, 673, 1340)),
    (84.16, .78, View(RIGHT, 789, 721)),
]
TIMES = [key[0] for key in CAMERA]


def camera(t):
    i = bisect_right(TIMES, t) - 1
    start, duration, view = CAMERA[i]
    if t >= start + duration:
        return view
    u = ease(t, start, start + duration)
    if start == 0:
        u = 1 - (1 - t / duration) ** 3.5
    return CAMERA[i-1][2].to(view, u)
