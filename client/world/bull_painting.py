"""A picture of people who leap over a bull, made after the one that was found in the palace of Knossos."""
from client.world.minoan import BLACK, BLUE, CREAM, DARK_RED, OCHRE, RED, Flat, Painting, smooth_line
from client.world.pieces import RgbColor

SKY: RgbColor = (0.36, 0.55, 0.66)
HIDE: RgbColor = (0.94, 0.86, 0.72)
SPOTS: RgbColor = (0.52, 0.25, 0.13)
OUTLINE: RgbColor = (0.24, 0.11, 0.08)
SUNBURNT, FAIR = (0.62, 0.27, 0.16), (0.97, 0.91, 0.82)
LENGTH, HEIGHT = 5.0, 1.85  # of the whole picture, when its size is 1

BODY: list[Flat] = [  # it gallops to the left, all four legs in the air
    (0.10, 0.58), (0.05, 0.70), (0.12, 0.80), (0.30, 0.93), (0.46, 1.05), (0.66, 1.13), (0.95, 1.27), (1.28, 1.25), (1.80, 1.07), (2.35, 1.08),
    (2.70, 1.00), (2.86, 0.78), (3.00, 0.55), (3.28, 0.38), (3.56, 0.29), (3.74, 0.16), (3.56, 0.11), (3.26, 0.20), (2.92, 0.29), (2.58, 0.38),
    (2.25, 0.40), (1.72, 0.33), (1.28, 0.27), (0.95, 0.15), (0.55, 0.06), (0.16, 0.00), (0.03, 0.08), (0.20, 0.14), (0.58, 0.21), (0.86, 0.36),
    (0.72, 0.50), (0.56, 0.60), (0.36, 0.60), (0.22, 0.53),
]
FAR_LEGS: tuple[list[Flat], ...] = (
    [(1.20, 0.50), (0.86, 0.34), (0.50, 0.30), (0.16, 0.27)], [(2.55, 0.60), (2.88, 0.38), (3.16, 0.20), (3.42, 0.06)],
)
PATCHES: tuple[list[Flat], ...] = (  # on the skin of the bull
    [(0.72, 1.12), (0.96, 1.24), (1.22, 1.23), (1.30, 1.02), (1.12, 0.92), (1.16, 0.70), (0.94, 0.62), (0.80, 0.78), (0.66, 0.86)],
    [(1.58, 1.10), (1.84, 1.03), (2.02, 1.03), (1.96, 0.86), (1.76, 0.72), (1.60, 0.52), (1.44, 0.56), (1.52, 0.78), (1.44, 0.96)],
    [(2.34, 1.05), (2.66, 0.98), (2.80, 0.78), (2.90, 0.60), (2.70, 0.50), (2.56, 0.66), (2.38, 0.70), (2.24, 0.88)],
    [(2.02, 0.56), (2.20, 0.62), (2.28, 0.50), (2.12, 0.43)],
    [(0.09, 0.62), (0.08, 0.72), (0.18, 0.76), (0.26, 0.66), (0.20, 0.57)],
)


def paint_leap(wall: Painting, size: float) -> None:
    """One holds the horns, another turns over the back, and the third one waits with open arms."""
    def bigger(points: list[Flat]) -> list[Flat]:
        return [((x + 0.75) * size, (y + 0.08) * size) for x, y in points]

    def curve(points: list[Flat], thick: float | list[float], tint: RgbColor) -> None:
        line = smooth_line(bigger(points))
        if isinstance(thick, list):  # one for every point: the others are between them
            count = len(line) - 1
            places = [i / count * (len(thick) - 1) for i in range(count + 1)]
            wall.line(line, [size * (thick[int(p)] + (thick[min(int(p) + 1, len(thick) - 1)] - thick[int(p)]) * (p % 1)) for p in places], tint)
        else:
            wall.line(line, thick * size, tint)

    def spot(middle: Flat, width: float, height: float, tint: RgbColor) -> None:
        wall.oval(bigger([middle])[0], width * size, height * size, tint, 18)

    def person(head: Flat, spine: list[Flat], limbs: list[list[Flat]], skin: RgbColor, locks: list[list[Flat]]) -> None:
        for limb in limbs:
            curve(limb, [0.105, 0.095, 0.060, 0.045], skin)
        curve(spine, [0.17, 0.10, 0.14], skin)
        spot(head, 0.155, 0.175, skin)
        wall.next_layer()
        curve(spine[-2:], [0.12, 0.155], BLUE if skin == FAIR else OCHRE)  # the cloth around the waist
        spot((head[0], head[1]), 0.02, 0.02, OUTLINE)
        wall.next_layer()
        for lock in locks:
            curve(lock, [0.075, 0.045, 0.022], BLACK)
        wall.next_layer()

    for leg in FAR_LEGS:
        curve(leg, [0.20, 0.13, 0.075, 0.055], SPOTS)
    curve([(2.70, 0.92), (2.92, 1.10), (3.16, 1.14), (3.40, 0.98)], [0.075, 0.045, 0.035, 0.03], OUTLINE)
    wall.next_layer()
    body = smooth_line(bigger(BODY), is_closed=True)
    wall.shape(body, HIDE)
    wall.next_layer()
    for patch in PATCHES:
        wall.shape(smooth_line(bigger(patch), is_closed=True)[::-1], SPOTS)
    curve([(3.40, 1.00), (3.47, 0.86), (3.45, 0.74)], [0.05, 0.10, 0.02], SPOTS)
    wall.next_layer()
    wall.line([*body, body[0]], 0.028 * size, OUTLINE)
    curve([(0.90, 0.38), (1.20, 0.60), (1.28, 0.92)], 0.020, OUTLINE)  # the shoulder and the thigh
    curve([(2.50, 0.48), (2.34, 0.68), (2.42, 0.92)], 0.020, OUTLINE)
    spot((0.40, 0.84), 0.10, 0.07, FAIR)
    curve([(0.12, 0.62), (0.24, 0.63), (0.30, 0.68)], 0.018, OUTLINE)  # the mouth
    wall.next_layer()
    spot((0.40, 0.84), 0.05, 0.055, BLACK)
    curve([(0.56, 0.98), (0.70, 0.96), (0.80, 0.86)], [0.05, 0.075, 0.02], SPOTS)  # the ear
    for horn in ([(0.50, 1.06), (0.52, 1.24), (0.40, 1.40), (0.20, 1.46)], [(0.44, 1.02), (0.36, 1.20), (0.16, 1.28), (-0.06, 1.20)]):
        curve(horn, [0.10, 0.085, 0.055, 0.015], OCHRE)
    wall.next_layer()
    person(
        (-0.32, 1.28), [(-0.32, 1.12), (-0.36, 0.88), (-0.38, 0.72)],
        [[(-0.38, 0.72), (-0.30, 0.46), (-0.42, 0.22), (-0.46, 0.02)], [(-0.36, 0.72), (-0.14, 0.50), (-0.12, 0.26), (-0.05, 0.05)],
         [(-0.32, 1.10), (-0.14, 1.02), (-0.02, 1.08), (0.10, 1.22)]],
        FAIR, [[(-0.34, 1.36), (-0.46, 1.22), (-0.50, 0.98)], [(-0.30, 1.37), (-0.42, 1.30), (-0.60, 1.08)]],
    )
    person(
        (1.50, 1.36), [(1.62, 1.38), (1.84, 1.52), (2.00, 1.50)],
        [[(2.00, 1.50), (2.24, 1.60), (2.42, 1.44), (2.62, 1.36)], [(2.00, 1.48), (2.20, 1.42), (2.34, 1.26), (2.52, 1.17)],
         [(1.62, 1.36), (1.56, 1.24), (1.58, 1.20), (1.52, 1.15)], [(1.66, 1.38), (1.74, 1.26), (1.72, 1.18), (1.76, 1.08)]],
        SUNBURNT, [[(1.46, 1.42), (1.36, 1.30), (1.22, 1.32)], [(1.45, 1.38), (1.38, 1.24), (1.26, 1.20)]],
    )
    person(
        (3.86, 1.28), [(3.88, 1.12), (3.92, 0.88), (3.94, 0.72)],
        [[(3.94, 0.72), (3.80, 0.48), (3.84, 0.24), (3.78, 0.03)], [(3.95, 0.72), (4.02, 0.46), (4.10, 0.24), (4.10, 0.03)],
         [(3.88, 1.10), (3.72, 1.00), (3.58, 1.12), (3.48, 1.26)], [(3.90, 1.08), (3.76, 0.94), (3.62, 1.00), (3.50, 1.08)]],
        FAIR, [[(3.90, 1.36), (4.02, 1.22), (4.06, 0.98)], [(3.86, 1.37), (3.98, 1.30), (4.16, 1.10)]],
    )


def paint_frame(wall: Painting, width: float, height: float) -> None:
    """Blue ground, and around it a border of small colored stones."""
    wall.band(0, width, 0, height, CREAM)
    wall.next_layer()
    edge = 0.17
    for side_width, side_height, is_upright in ((width, 0, False), (width, height - edge, False), (0, height, True), (width - edge, height, True)):
        length = height if is_upright else width
        count = round(length / 0.21)
        for i in range(count):
            low, high = length * (i + 0.08) / count, length * (i + 0.92) / count
            tint = (RED, OCHRE, BLUE, DARK_RED, CREAM)[i % 5]
            if is_upright:
                wall.band(side_width + 0.02, side_width + edge - 0.02, low, high, tint)
            else:
                wall.band(low, high, side_height + 0.02, side_height + edge - 0.02, tint)
    wall.band(edge, width - edge, edge, height - edge, SKY)
    wall.next_layer()
    wall.band(edge, width - edge, edge, edge + 0.07, OCHRE)
    wall.next_layer()
