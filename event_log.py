"""Step 0 - Event logger.

Every action the builder takes is recorded here as one event (a dict).
The log is the single source of truth: the video is rendered from it later,
so the physics never has to be re-run just to change the video.
"""
import json


class EventLog:
    def __init__(self):
        self.events = []

    def add(self, kind, text, **data):
        """kind = short tag (PLACE, CHECK, SUPPORT, ...), text = human-readable line."""
        event = {"step": len(self.events), "kind": kind, "text": text}
        event.update(data)
        self.events.append(event)
        print(f"step {event['step']:4d} | {kind:<12}| {text}")
        return event

    def save(self, json_path, txt_path):
        with open(json_path, "w") as f:
            json.dump(self.events, f, indent=1)
        with open(txt_path, "w") as f:
            for e in self.events:
                f.write(f"step {e['step']:4d} | {e['kind']:<12}| {e['text']}\n")
