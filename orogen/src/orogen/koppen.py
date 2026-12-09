import numpy

# Beck et al. 2018, https://doi.org/10.1038/sdata.2018.214, plus As
CLASSES = [
    (1, "Af", (0, 0, 255)),
    (2, "Am", (0, 120, 255)),
    (3, "Aw", (70, 170, 250)),
    (4, "BWh", (255, 0, 0)),
    (5, "BWk", (255, 150, 150)),
    (6, "BSh", (245, 165, 0)),
    (7, "BSk", (255, 220, 100)),
    (8, "Csa", (255, 255, 0)),
    (9, "Csb", (200, 200, 0)),
    (10, "Csc", (150, 150, 0)),
    (11, "Cwa", (150, 255, 150)),
    (12, "Cwb", (100, 200, 100)),
    (13, "Cwc", (50, 150, 50)),
    (14, "Cfa", (200, 255, 80)),
    (15, "Cfb", (100, 255, 80)),
    (16, "Cfc", (50, 200, 0)),
    (17, "Dsa", (255, 0, 255)),
    (18, "Dsb", (200, 0, 200)),
    (19, "Dsc", (150, 50, 150)),
    (20, "Dsd", (150, 100, 150)),
    (21, "Dwa", (170, 175, 255)),
    (22, "Dwb", (90, 120, 220)),
    (23, "Dwc", (75, 80, 180)),
    (24, "Dwd", (50, 0, 135)),
    (25, "Dfa", (0, 255, 255)),
    (26, "Dfb", (55, 200, 255)),
    (27, "Dfc", (0, 125, 125)),
    (28, "Dfd", (0, 70, 95)),
    (29, "ET", (178, 178, 178)),
    (30, "EF", (102, 102, 102)),
    (31, "As", (130, 150, 255)),
]

CODE = {name: code for code, name, _ in CLASSES}

# Names after Kottek et al. 2006, https://doi.org/10.1127/0941-2948/2006/0130,
# and Peel et al. 2007, https://doi.org/10.5194/hess-11-1633-2007
DESCRIPTIONS = {
    "Af": "Tropical rainforest",
    "Am": "Tropical monsoon",
    "Aw": "Tropical savanna, dry winter",
    "BWh": "Hot desert",
    "BWk": "Cold desert",
    "BSh": "Hot steppe",
    "BSk": "Cold steppe",
    "Csa": "Mediterranean, hot summer",
    "Csb": "Mediterranean, warm summer",
    "Csc": "Mediterranean, cool summer",
    "Cwa": "Dry-winter subtropical, hot summer",
    "Cwb": "Dry-winter subtropical, warm summer",
    "Cwc": "Dry-winter subtropical, cool summer",
    "Cfa": "Humid subtropical",
    "Cfb": "Oceanic",
    "Cfc": "Subpolar oceanic",
    "Dsa": "Dry-summer continental, hot summer",
    "Dsb": "Dry-summer continental, warm summer",
    "Dsc": "Dry-summer continental, cool summer",
    "Dsd": "Dry-summer continental, very cold winter",
    "Dwa": "Dry-winter continental, hot summer",
    "Dwb": "Dry-winter continental, warm summer",
    "Dwc": "Dry-winter continental, cool summer",
    "Dwd": "Dry-winter continental, very cold winter",
    "Dfa": "Humid continental, hot summer",
    "Dfb": "Humid continental, warm summer",
    "Dfc": "Subarctic",
    "Dfd": "Subarctic, very cold winter",
    "ET": "Tundra",
    "EF": "Ice cap",
    "As": "Tropical savanna, dry summer",
}


# Kottek et al. 2006, https://doi.org/10.1127/0941-2948/2006/0130
def classify(temperature, precipitation) -> numpy.ndarray:
    t, p = numpy.asarray(temperature), numpy.asarray(precipitation)
    order = numpy.argsort(t, axis=0)
    p_summer = numpy.take_along_axis(p, order[6:], axis=0)
    p_winter = numpy.take_along_axis(p, order[:6], axis=0)
    t_ann, t_max, t_min = t.mean(axis=0), t.max(axis=0), t.min(axis=0)
    p_ann = p.mean(axis=0) * 365.25 / 30
    p_min = p.min(axis=0)
    ps_min, ps_max = p_summer.min(axis=0), p_summer.max(axis=0)
    pw_min, pw_max = p_winter.min(axis=0), p_winter.max(axis=0)

    summer_share = p_summer.sum(axis=0) / numpy.maximum(p.sum(axis=0), 1e-9)
    p_threshold = 2 * t_ann + numpy.select(
        [summer_share >= 2 / 3, summer_share <= 1 / 3], [28, 0], 14
    )
    hot = t_ann >= 18
    arid = numpy.select(
        [p_ann < 5 * p_threshold, True],
        [
            numpy.where(hot, CODE["BWh"], CODE["BWk"]),
            numpy.where(hot, CODE["BSh"], CODE["BSk"]),
        ],
    )
    tropical = numpy.select(
        [p_min >= 60, p_ann >= 25 * (100 - p_min), ps_min < 60],
        [CODE["Af"], CODE["Am"], CODE["As"]],
        CODE["Aw"],
    )
    dry_summer = (ps_min < pw_min) & (pw_max > 3 * ps_min) & (ps_min < 40)
    dry_winter = (pw_min < ps_min) & (ps_max > 10 * pw_min)
    second = numpy.select([dry_summer, dry_winter], ["s", "w"], "f")
    group = numpy.where(t_min > -3, "C", "D")
    third = numpy.select(
        [t_max >= 22, (t >= 10).sum(axis=0) >= 4, (group == "D") & (t_min <= -38)],
        ["a", "b", "d"],
        "c",
    )
    temperate = numpy.vectorize(CODE.get)(
        numpy.char.add(numpy.char.add(group, second), third)
    )
    return numpy.select(
        [
            t_max < 0,
            t_max < 10,
            p_ann < 10 * p_threshold,
            t_min >= 18,
        ],
        [CODE["EF"], CODE["ET"], arid, tropical],
        temperate,
    )


def coarsened(codes, height: int, width: int) -> numpy.ndarray:
    rows, cols = codes.shape
    lat = 90 - 180 * (numpy.arange(rows) + 0.5) / rows
    row = numpy.arange(rows) * height // rows
    col = numpy.arange(cols) * width // cols
    index = (row[:, None] * width + col[None, :]).ravel()
    weight = numpy.repeat(numpy.cos(numpy.radians(lat)), cols)
    flat = codes.ravel()
    size = height * width
    total = numpy.bincount(index, weight, size)
    votes = numpy.stack(
        [numpy.bincount(index, weight * (flat == code), size) for code, _, _ in CLASSES]
    )
    winner = numpy.array([code for code, _, _ in CLASSES], float)[votes.argmax(axis=0)]
    classified = votes.sum(axis=0) >= total / 2
    return numpy.where(classified, winner, numpy.nan).reshape(height, width)
