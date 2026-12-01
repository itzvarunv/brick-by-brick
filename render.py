"""Step 6 - Render the video from the log alone (no physics re-run)."""
import json
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FFMpegWriter
from matplotlib.patches import Rectangle

BG, SHELL, PILLAR, CENTER, NEW, FAIL, GHOST, TEXT = (
    "#000000", "#bdbdbd", "#ff9f1c", "#00e5ff", "#39ff14", "#ff2e63", "#333333", "#ffffff")


def replay(events):
    """Yield (event, current bricks dict, ghost bricks, highlight id, failing ids)."""
    current, ghost = {}, []
    for e in events:
        highlight, failing = None, e.get("failing", [])
        k = e["kind"]
        if k == "START":
            ghost = e["bricks"]
        elif k == "PLACE":
            current[e["brick"]["id"]] = e["brick"]
            highlight = e["brick"]["id"]
        elif k == "SUPPORT":
            for b in e["bricks"]:
                current[b["id"]] = b
        elif k == "REMOVE":
            current.pop(e["brick"], None)
        yield e, current, ghost, highlight, failing


def render(log_path, video_path, fps=8):
    events = json.load(open(log_path))
    all_b = [b for e in events for b in e.get("bricks", []) if isinstance(b, dict)]
    x0 = min(b["x"] for b in all_b) - 200
    x1 = max(b["x"] + b["w"] for b in all_b) + 200
    z1 = max(b["z"] + b["h"] for b in all_b) + 400

    fig, ax = plt.subplots(figsize=(8, 8), dpi=100)
    fig.patch.set_facecolor(BG)
    writer = FFMpegWriter(fps=fps)
    with writer.saving(fig, video_path, dpi=100):
        for e, current, ghost, highlight, failing in replay(events):
            ax.clear()
            ax.set_facecolor(BG)
            ax.set_xlim(x0, x1)
            ax.set_ylim(-100, z1)
            ax.set_aspect("equal")
            ax.tick_params(colors=TEXT)
            for s in ax.spines.values():
                s.set_color(GHOST)
            ax.set_xlabel("x (mm)", color=TEXT)
            ax.set_ylabel("z (mm)", color=TEXT)
            ax.axhline(0, color=TEXT, lw=1.5)
            for b in ghost:  # target outline
                ax.add_patch(Rectangle((b["x"], b["z"]), b["w"], b["h"], fill=False,
                                       ec=GHOST, lw=0.8, ls="--"))
            show = current if e["kind"] not in ("START", "FINAL_CHECK", "ABORT") or current \
                else {b["id"]: b for b in ghost}
            for bid, b in show.items():
                if bid in failing:
                    fc = FAIL
                elif bid == highlight:
                    fc = NEW
                elif b["kind"] == "pillar":
                    fc = PILLAR
                elif b["kind"] == "centering":
                    fc = CENTER
                else:
                    fc = SHELL
                ax.add_patch(Rectangle((b["x"], b["z"]), b["w"], b["h"], fc=fc, ec=BG, lw=0.8))
            colour = FAIL if (failing or e["kind"] == "ABORT") else (NEW if e["kind"] == "DONE" else TEXT)
            ax.set_title(f"step {e['step']} | {e['kind']}\n{e['text']}", color=colour,
                         fontsize=9, loc="left", wrap=True)
            frames = 12 if e["kind"] in ("FINAL_CHECK", "BASE", "DONE", "ABORT") else 1
            for _ in range(frames):
                writer.grab_frame()
    plt.close(fig)


if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2])
