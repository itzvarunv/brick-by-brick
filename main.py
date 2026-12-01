"""Structure builder (2D) - runs steps 0-6 for one shape.

Usage:  python3 main.py [shape ...]
        shape = sail | pointed_arch | a_frame | bullet | tall_arch (default: all)
Outputs go to output/<shape>_build_log.json, _build_log.txt, _build.mp4
"""
import os
import sys
from event_log import EventLog
from shape import SHAPES, voxelise
from builder import run
from render import render

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")


def build(name):
    os.makedirs(OUT, exist_ok=True)
    log = EventLog()                       # step 0
    shape_fn, H = SHAPES[name]
    rows = voxelise(shape_fn, H)           # step 1
    run(rows, log, name)                   # steps 2-5
    base = os.path.join(OUT, f"{name}_build")
    log.save(base + "_log.json", base + "_log.txt")
    render(base + "_log.json", base + ".mp4")   # step 6
    print(f"saved {base}.mp4")


if __name__ == "__main__":
    for name in (sys.argv[1:] or list(SHAPES)):
        build(name)
