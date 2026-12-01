"""Stability check - rigid-block equilibrium as a linear program (LP).

Model (dry contact, no mortar):
  * every brick is a rigid block of mass m = rho * w * h * depth
  * bricks touch along interfaces; each interface has 2 end points k
  * at each point: N_k = normal force (N), must be >= 0 (push only, no pull)
                   T_k = friction force (N), |T_k| <= mu * N_k
  * every brick must satisfy  sum Fx = 0,  sum Fz = 0,  sum M = 0
    (the "0 torque" condition - net moment on each brick is zero)

Diagnostic trick: each brick also gets a VIRTUAL upward force v_b >= 0 at
its centroid, and the LP minimises sum(v_b).
  * min = 0  -> real contact forces alone hold everything: STABLE
  * min > 0  -> bricks with v_b > 0 cannot be held: they need SUPPORT
"""
import numpy as np
from scipy.optimize import linprog

RHO = 1900.0     # brick density, kg/m^3
DEPTH = 0.1      # out-of-plane brick depth, m (2D slice thickness)
G = 9.81         # gravitational acceleration, m/s^2
MU = 0.6         # brick-on-brick friction coefficient (dimensionless)
GROUND = None    # marker for the fixed ground


def weight(b):
    """Brick weight W = m * g in N (sizes converted mm -> m)."""
    return RHO * (b.w / 1000) * (b.h / 1000) * DEPTH * G


def find_contacts(bricks):
    """Return list of (lower/left brick or GROUND, upper/right brick, [p1, p2], n).

    n = unit normal pointing from the first brick into the second.
    All coordinates are integer mm, so touching tests are exact.
    """
    contacts = []
    for b in bricks:
        if b.z == 0:  # sits on the ground
            contacts.append((GROUND, b, [(b.x, 0), (b.x + b.w, 0)], (0, 1)))
    for a in bricks:
        for b in bricks:
            if a is b:
                continue
            # b sits on top of a
            if a.z + a.h == b.z:
                lo, hi = max(a.x, b.x), min(a.x + a.w, b.x + b.w)
                if hi > lo:
                    contacts.append((a, b, [(lo, b.z), (hi, b.z)], (0, 1)))
            # b touches a on a's right side (same layer)
            if a.z == b.z and a.x + a.w == b.x:
                contacts.append((a, b, [(b.x, b.z), (b.x, b.z + b.h)], (1, 0)))
    return contacts


def check(bricks):
    """Run the LP. Returns dict with feasible flag and support needs per brick."""
    bricks = list(bricks)
    if not bricks:
        return {"feasible": True, "virtual_total_N": 0.0, "needs": {}}
    index = {b.id: i for i, b in enumerate(bricks)}
    contacts = find_contacts(bricks)

    # variables: for each contact point -> N, T ; then v_b per brick
    points = []  # (lower, upper, point_m, n, t)
    for lower, upper, pts, n in contacts:
        t = (n[1], n[0])
        for p in pts:
            points.append((lower, upper, (p[0] / 1000, p[1] / 1000), n, t))
    n_pts, n_b = len(points), len(bricks)
    n_var = 2 * n_pts + n_b

    A_eq = np.zeros((3 * n_b, n_var))
    b_eq = np.zeros(3 * n_b)
    centroids = [((b.x + b.w / 2) / 1000, (b.z + b.h / 2) / 1000) for b in bricks]

    for k, (lower, upper, p, n, t) in enumerate(points):
        iN, iT = 2 * k, 2 * k + 1
        for body, sign in ((upper, +1), (lower, -1)):
            if body is GROUND:
                continue
            i = index[body.id]
            cx, cz = centroids[i]
            rx, rz = p[0] - cx, p[1] - cz            # lever arm, m
            # force per unit N and per unit T on this body
            for col, (fx, fz) in ((iN, n), (iT, t)):
                fx, fz = sign * fx, sign * fz
                A_eq[3 * i + 0, col] += fx           # sum Fx
                A_eq[3 * i + 1, col] += fz           # sum Fz
                A_eq[3 * i + 2, col] += rx * fz - rz * fx   # sum M (N*m)

    for i, b in enumerate(bricks):
        A_eq[3 * i + 1, 2 * n_pts + i] = 1.0        # virtual support v_b
        b_eq[3 * i + 1] = weight(b)                 # contact + v = W

    # friction cone: T - mu N <= 0 and -T - mu N <= 0
    A_ub = np.zeros((2 * n_pts, n_var))
    for k in range(n_pts):
        A_ub[2 * k, 2 * k + 1], A_ub[2 * k, 2 * k] = 1, -MU
        A_ub[2 * k + 1, 2 * k + 1], A_ub[2 * k + 1, 2 * k] = -1, -MU
    b_ub = np.zeros(2 * n_pts)

    bounds = [(0, None), (None, None)] * n_pts + [(0, None)] * n_b
    cost = np.zeros(n_var)
    cost[2 * n_pts:] = 1.0

    res = linprog(cost, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq,
                  bounds=bounds, method="highs")
    if not res.success:
        raise RuntimeError(f"LP solver failed: {res.message}")

    v = res.x[2 * n_pts:]
    tol = 1e-6 * sum(weight(b) for b in bricks)
    needs = {bricks[i].id: float(v[i]) for i in range(n_b) if v[i] > tol}
    return {"feasible": not needs, "virtual_total_N": float(v.sum()), "needs": needs}
