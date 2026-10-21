import numpy

from orogen import drainage

MIN_LAKE_DEPTH = 1.0
MIN_LAKE_CELLS = 4
SALT_FLAT_SHARE = 0.1
NONE, LAKE, TERMINAL, SALT_FLAT = 0, 1, 2, 3
KINDS = {LAKE: "lake", TERMINAL: "terminal lake", SALT_FLAT: "salt flat"}


# Fill-Spill-Merge (Barnes, Callaghan & Wickert 2021,
# https://doi.org/10.5194/esurf-9-105-2021) on one level: every depression of
# the flood is filled by its inflow until it spills, or until evaporation from
# its open water takes all of it; nested depressions are not merged separately.
def balance(
    z, filled, label, spill, receiver, found, land_runoff, open_water, evaporating
) -> dict:
    count = max(int(label.max()) + 1, 1)
    inside = label >= 0
    bed = inside & (filled - z >= MIN_LAKE_DEPTH)
    exits = inside & (label[receiver] != label)
    terminal = numpy.zeros(count, bool)
    while True:
        dry = inside & terminal[label.clip(min=0)]
        values = numpy.where(bed & ~dry, open_water, land_runoff)
        flow = drainage.accumulate(values, receiver, found, numpy.where(dry, 0.0, 1.0))
        outflow = numpy.bincount(label[exits], flow[exits], count)
        newly = (outflow <= 0) & ~terminal
        if not newly.any():
            break
        terminal |= newly
    inflow = numpy.bincount(label[dry], flow[dry], count)
    kind = numpy.where(bed & ~dry, LAKE, NONE).astype(numpy.uint8)
    level = numpy.where(terminal, numpy.nan, 0.0)
    spilling = numpy.flatnonzero(~terminal)
    lake_cells = numpy.bincount(label[kind == LAKE], minlength=count)
    small = spilling[lake_cells[spilling] < MIN_LAKE_CELLS]
    kind[inside & (kind == LAKE) & numpy.isin(label, small)] = NONE
    level[spilling] = z[spill[spilling]]
    members = numpy.argsort(label, kind="stable")
    starts = numpy.searchsorted(label[members], numpy.arange(count + 1))
    for d in numpy.flatnonzero(terminal):
        cells = members[starts[d] : starts[d + 1]]
        if not cells.size:
            continue
        cells = cells[numpy.argsort(z[cells], kind="stable")]
        demand = numpy.cumsum(evaporating[cells])
        reached = int(numpy.searchsorted(demand, inflow[d])) + 1
        if reached >= MIN_LAKE_CELLS:
            kind[cells[:reached]] = TERMINAL
            level[d] = z[cells[min(reached, cells.size) - 1]]
        else:
            depth = filled[cells] - z[cells]
            flat = cells[depth >= (1 - SALT_FLAT_SHARE) * depth.max()]
            if flat.size >= MIN_LAKE_CELLS:
                kind[flat] = SALT_FLAT
            level[d] = z[cells[0]]
    return {
        "kind": kind,
        "flow": flow,
        "terminal": terminal,
        "level": level,
        "inflow": inflow,
    }
