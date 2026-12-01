"""Steps 2-5 - final check, base, layer-by-layer build with pillars, support removal."""
from shape import Brick, BRICK_W, BRICK_H
from stability import check, weight

MAX_SUPPORT_TRIES = 10   # pillar attempts per placement before giving up


def ids(bricks):
    return [b.id for b in bricks]


def overlap(b, x0, x1):
    """Horizontal overlap (mm) between brick b and the span [x0, x1]."""
    return min(b.x + b.w, x1) - max(b.x, x0)


def make_pillar(target, built, next_id):
    """Vertical pillar of bricks under `target`, from the ground or from the
    highest existing brick it would land on. Tries small sideways shifts if the
    space straight below is already occupied. Returns list of new bricks or None."""
    # candidate x positions: straight below, small shifts, and every position
    # that just clears an existing brick's edge - all must still touch the target
    cands = {target.x + s for s in (0, BRICK_W // 4, -BRICK_W // 4, BRICK_W // 2, -BRICK_W // 2)}
    for b in built:
        if b.row < target.row:
            cands.update((b.x + b.w, b.x - BRICK_W))
    cands = [px for px in cands if overlap(target, px, px + BRICK_W) > 0]
    cands.sort(key=lambda px: abs(px - target.x))   # prefer most overlap
    for px in cands:
        top = -1  # highest row below target that blocks this column
        for b in built:
            if b.row < target.row and overlap(b, px, px + BRICK_W) > 0:
                top = max(top, b.row)
        if top < target.row - 1:
            return [Brick(f"P{next_id + i}", px, r * BRICK_H, r, kind="pillar")
                    for i, r in enumerate(range(top + 1, target.row))]
    return None


def free_interval(row, x, built):
    """Free horizontal gap (x0, x1) in layer `row` that contains x, or None if x
    is inside a brick. Sides with nothing are capped at one brick width away."""
    x0, x1 = x - BRICK_W, x + BRICK_W
    for b in built:
        if b.row != row:
            continue
        if b.x <= x < b.x + b.w:
            return None
        if b.x + b.w <= x:
            x0 = max(x0, b.x + b.w)
        else:
            x1 = min(x1, b.x)
    return x0, x1


def make_centering(target, built, next_id):
    """Centering column (used when no pillar fits): a temporary column whose
    HEAD fills the whole free gap under the target's overhang, so it touches
    the walls on both sides; below the head it is at most one brick wide and
    goes down to the ground or onto whatever is below it."""
    R = target.row - 1
    if R < 0:
        return None
    for x in range(target.x, target.x + target.w, 10):
        gap = free_interval(R, x, built)
        if gap:
            break
    else:
        return None
    head = Brick(f"C{next_id}", gap[0], R * BRICK_H, R, kind="centering", w=gap[1] - gap[0])
    column = [head]
    xc = (gap[0] + gap[1]) // 2
    for r in range(R - 1, -1, -1):
        g = free_interval(r, xc, built)
        if not g:
            break   # stands on the brick below
        x0, x1 = max(g[0], xc - BRICK_W // 2), min(g[1], xc + BRICK_W // 2)
        column.append(Brick(f"C{next_id + len(column)}", x0, r * BRICK_H, r,
                            kind="centering", w=x1 - x0))
    return list(reversed(column))   # bottom first, like pillars


def run(rows, log, shape_name):
    structure = [b for row in rows for b in row]
    log.add("START", f"shape '{shape_name}': {len(rows)} layers, {len(structure)} shell bricks, "
            f"brick {BRICK_W} x {BRICK_H} mm, W = {weight(structure[0]):.1f} N each",
            bricks=[b.to_dict() for b in structure])

    # ---- Step 2: can the finished structure stand on its own? ----
    res = check(structure)
    if not res["feasible"]:
        log.add("FINAL_CHECK", f"FAIL - finished structure cannot stand: {len(res['needs'])} bricks "
                f"unsupported (missing {res['virtual_total_N']:.1f} N). Build aborted.",
                feasible=False, failing=list(res["needs"]))
        log.add("ABORT", "Design rejected before construction.")
        return False
    log.add("FINAL_CHECK", "PASS - finished structure stands on its own", feasible=True, failing=[])

    # ---- Step 3: confirm base ----
    base = rows[0]
    if any(b.z != 0 for b in base):
        log.add("ABORT", "Base layer is not on the ground.")
        return False
    span = (min(b.x for b in base), max(b.x + b.w for b in base))
    log.add("BASE", f"base confirmed: {len(base)} bricks on ground, footprint x = "
            f"{span[0]}..{span[1]} mm", bricks=ids(base))

    # ---- Step 4: build layer by layer ----
    built, pillars, next_pid, next_cid = [], [], 0, 0
    for row in rows:
        for brick in row:
            built.append(brick)
            log.add("PLACE", f"brick {brick.id} at x = {brick.x} mm, layer {brick.row}",
                    brick=brick.to_dict())
            res = check(built)
            tries = 0
            while not res["feasible"]:
                failing = list(res["needs"])
                log.add("CHECK", f"UNSTABLE - unsupported: {', '.join(failing)} "
                        f"(missing {res['virtual_total_N']:.1f} N)", feasible=False, failing=failing)
                tries += 1
                if tries > MAX_SUPPORT_TRIES:
                    log.add("ABORT", "could not stabilise with pillars")
                    return False
                by_id = {b.id: b for b in built}
                added = False
                for fid in failing:
                    target = by_id[fid]
                    pillar, what = make_pillar(target, built, next_pid), "pillar"
                    if not pillar:
                        pillar, what = make_centering(target, built, next_cid), "centering"
                    if not pillar:
                        continue
                    if what == "pillar":
                        next_pid += len(pillar)
                    else:
                        next_cid += len(pillar)
                    built.extend(pillar)
                    pillars.append(pillar)
                    lands = "ground" if pillar[0].row == 0 else f"brick in layer {pillar[0].row - 1}"
                    if what == "pillar":
                        text = (f"pillar of {len(pillar)} bricks under {fid} at x = "
                                f"{pillar[0].x} mm (stands on {lands})")
                    else:
                        head = pillar[-1]
                        text = (f"no room for a pillar -> centering column under {fid}: "
                                f"{len(pillar)} blocks, head spans x = {head.x}..{head.x + head.w} mm "
                                f"(stands on {lands})")
                    log.add("SUPPORT", text, for_brick=fid, support=what,
                            bricks=[p.to_dict() for p in pillar])
                    added = True
                if not added:
                    log.add("ABORT", f"no room for a pillar under {', '.join(failing)}")
                    return False
                res = check(built)
            log.add("CHECK", "stable", feasible=True, failing=[])

    # ---- Step 5: remove supports (last pillar first, each pillar top-down) ----
    for pillar in reversed(pillars):
        for p in reversed(pillar):
            built.remove(p)
            res = check(built)
            if not res["feasible"]:
                log.add("REMOVE", f"removed {p.id} -> UNSTABLE: {', '.join(res['needs'])}",
                        brick=p.id, feasible=False, failing=list(res["needs"]))
                log.add("ABORT", "support removal failed")
                return False
            log.add("REMOVE", f"removed support brick {p.id} - still stable",
                    brick=p.id, feasible=True, failing=[])

    n_pil = sum(1 for p in pillars if p[0].kind == "pillar")
    n_cen = len(pillars) - n_pil
    n_blk = sum(len(p) for p in pillars)
    log.add("DONE", f"complete: {len(structure)} shell bricks; {n_pil} pillars + {n_cen} centering "
            f"columns ({n_blk} temporary blocks) used and removed")
    return True
