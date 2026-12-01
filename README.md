# brick_by_brick

Give it a shape, and it plans how to build that shape **one brick at a time**: it checks that the finished structure can stand on its own, lays bricks layer by layer, checks for collapse after every brick, adds temporary supports wherever something would fall, removes them at the end, and outputs a **full log + a video** of the whole build.

Current version: **2D** (a cross-section of a hollow shell). 3D (STL input) is next.

![Pointed arch build with a pillar and a centering column](assets/pointed_arch_supports.png)

---

## Where it started

The idea began as a hand-written plan: input a 3D file, confirm the base, lay fixed-size bricks (`dx`), detect where a curving wall would tip, put vertical pillars under it, keep going, and output a log + video.

![Hand-written plan](assets/hand_notes_structure_builder_plan.jpg)

---

## How it works

```mermaid
flowchart TD
    A["Shape: edges x_L(z), x_R(z)"] --> B[Step 1: voxelise into a hollow shell of fixed-size bricks]
    B --> C{Step 2: can the FINISHED structure stand?}
    C -- No --> X[Reject design, log the failing bricks]
    C -- Yes --> D[Step 3: confirm the base is on the ground]
    D --> E[Step 4: place next brick]
    E --> F{Stability check - LP}
    F -- Unstable --> G{Room for a vertical pillar?}
    G -- Yes --> H[Add pillar]
    G -- No --> I[Add centering column]
    H --> F
    I --> F
    F -- Stable --> J{More bricks?}
    J -- Yes --> E
    J -- No --> K[Step 5: remove supports, top-down, checking after each]
    K --> L[Step 6: render video from the log]
    S[(Step 0: event log)] -. records every step .-> L
```

### Step 1 - shape to bricks
A shape is a Python function giving the left and right edges `x_L(z)`, `x_R(z)` (mm) at height `z` (mm). Each 100 mm layer gets one fixed-size brick (200 x 100 mm) on each edge, so the result is a **hollow shell**: no floor, no interior.
Curves are followed by **offsetting** each layer sideways (corbelling), never by resizing bricks. Near the top, if the gap between the walls is under half a brick, the two bricks are closed together so the halves can lean on each other.

### The stability check (the "0 torque" condition)
Bricks are rigid blocks in **dry contact** (no mortar): contacts can push but never pull.

For every brick `i`:

- `ΣF_x = 0`, `ΣF_z = 0`, `ΣM = 0` (net force and net moment on each brick are zero)
- at each contact point: `N ≥ 0` (normal force, N, push only) and `|T| ≤ μN` (friction force T, N)
- weight `W = m g`, with `m = ρ · w · h · depth`

| Symbol | Meaning | Value |
|---|---|---|
| `N` | normal contact force | unknown, N |
| `T` | friction contact force | unknown, N |
| `μ` | friction coefficient brick-on-brick | 0.6 |
| `ρ` | brick density | 1900 kg/m³ |
| `w`, `h` | brick width, height | 0.2 m, 0.1 m |
| `depth` | out-of-plane thickness of the 2D slice | 0.1 m |
| `g` | gravity | 9.81 m/s² |
| `v` | virtual upward helper force per brick | ≥ 0, N |

All of this is one **linear program** (`scipy.optimize.linprog`) that minimises the sum of the virtual forces `v`:
- `min Σv = 0` → real contact forces can hold everything → **stable**
- `min Σv > 0` → the bricks with `v > 0` **need support**

### Supports
1. **Vertical pillar**: a stack of bricks under the failing brick, from the ground or from whatever it lands on.
2. **Centering column**: when the inside is too narrow for a pillar, a temporary column whose head fills the whole gap and touches both walls. This is the same idea as the wooden *centering* masons use to build arches.

Supports are removed **top-down** at the end, with a stability check after each removal.

### Log + video
Every action is an event in `output/<shape>_build_log.json` (+ a readable `.txt`). The video is rendered **from the log only**, so it can be re-rendered without re-running the physics.

---

## Results

Five test shapes so far. Three of them mid-build, left to right `a_frame`, `bullet`, `tall_arch` (orange = pillar, cyan = centering column):

![Three shapes mid-build](assets/three_shapes.png)

| Shape | Result |
|---|---|
| `sail` (the shape from the hand notes) | **Rejected at step 2**: the vertical wall can't take the push of the leaning one |
| `pointed_arch` | 1 pillar + 1 centering column |
| `a_frame` | 3 pillars + 1 centering column |
| `bullet` | 3 pillars (one stands on top of the other two) |
| `tall_arch` | 3 pillars + 1 centering column |

The step-2 check doing its job on the sail (red = bricks that can't be held):

![Sail rejected](assets/sail_rejected.png)

Finished arch after all supports are removed:

![Pointed arch done](assets/pointed_arch_done.png)

---

## Run it

```bash
pip3 install -r requirements.txt
brew install ffmpeg            # needed to write the .mp4

python3 main.py                # all shapes
python3 main.py bullet         # one shape
python3 render.py output/bullet_build_log.json output/bullet_build.mp4   # re-render video only
```

Outputs land in `output/`.

**Make your own shape:** write an edge function in `shape.py`, add it to `SHAPES` as `"name": (function, height_mm)`, then run `python3 main.py name`.

---

## Files

| File | Role |
|---|---|
| `main.py` | runs steps 0-6 for each shape |
| `event_log.py` | step 0: event log |
| `shape.py` | step 1: test shapes + voxelising into a hollow shell |
| `stability.py` | rigid-block equilibrium LP |
| `builder.py` | steps 2-5: final check, base, build with supports, removal |
| `render.py` | step 6: video from the log |
| `old_versions/` | first version with pillars only: the arch build aborted with "no room for a pillar", which led to the centering column |

---

## Next

- **3D**: STL input, 6 equilibrium equations per brick
- Choosing the build order (e.g. both sides inward) to use fewer supports
- Removal order: supports that stand *on* the structure add load, so the order of removal can matter
