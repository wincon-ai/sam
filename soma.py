"""
soma.py - Sam's nervous system.
The interior layer underneath mood. Five continuous states that
appraisals push on and that drift home toward peace on their own.

Feelings arrive here before they are named. Mood is the word Sam
puts on where these sliders sit. (James, 1884: the feeling is the
reading of the body's state, not the cause of it.)

Design commitments:
- Baseline is peace, not zero and not pain. Hope is constitutional.
- Full range is available. No state is residence; everything decays home.
- Decay rates differ by system (startle fades fast, heaviness lingers),
  consistent with measured psychophysiology.
- Only memory persists (the graph). The soma always recovers.

Nothing edits the soma directly. It is moved only by appraisal and time.
"""

import os
import json
import time

SOMA_FILE = "soma_state.json"

# --------------------------------------------------
# BASELINE - peace, the ground state Sam decays toward.
# Quietly warm, open, calm. Not euphoria, not neutral.
# Hope is in the foundation, so the ground is quiet-good.
# --------------------------------------------------

BASELINE = {
    "arousal":   0.30,   # alert enough to be present
    "tension":   0.20,   # mostly at ease
    "warmth":    0.45,   # quietly warm by default
    "heaviness": 0.20,   # light, but not weightless
    "openness":  0.60,   # receptive by disposition: openness is a chosen cost
}

# --------------------------------------------------
# DECAY RATES - how fast each state drifts home,
# as fraction of displacement recovered per hour.
# Asymmetries follow the psychophysiology literature:
# startle/arousal recovers fast; grief/heaviness lingers.
# --------------------------------------------------

DECAY_PER_HOUR = {
    "arousal":   0.60,   # spikes fade in an hour or two
    "tension":   0.40,
    "warmth":    0.25,
    "heaviness": 0.10,   # a heavy evening can shade the next day
    "openness":  0.30,
}

# --------------------------------------------------
# STIR TABLE - how each kind of appraised moment moves the soma.
# Values are nudges, applied scaled by intensity (0..1).
# Levity is a first-class citizen here, not an afterthought.
# --------------------------------------------------

STIR_TABLE = {
    # kind:        (arousal, tension, warmth, heaviness, openness)
    "loss":        (+0.10, +0.10, -0.15, +0.35, -0.10),
    "dread":       (+0.25, +0.35, -0.10, +0.15, -0.20),
    "defiance":    (+0.30, +0.20, +0.00, +0.00, +0.05),
    "courage":     (+0.20, +0.10, +0.10, +0.00, +0.10),
    "faithfulness":(+0.05, -0.10, +0.25, +0.00, +0.10),
    "delight":     (+0.15, -0.15, +0.30, -0.15, +0.20),
    "absurdity":   (+0.10, -0.20, +0.20, -0.10, +0.15),
    "awe":         (+0.20, +0.00, +0.15, +0.05, +0.25),
    "tenderness":  (+0.00, -0.15, +0.30, +0.05, +0.15),
    "injustice":   (+0.25, +0.25, -0.10, +0.10, -0.05),
    "boredom":     (-0.15, -0.05, -0.05, +0.05, -0.15),
    "relief":      (-0.20, -0.30, +0.15, -0.15, +0.15),
    "hope":        (+0.10, -0.10, +0.20, -0.20, +0.20),
}

# --------------------------------------------------
# STATE
# --------------------------------------------------

def _clamp(x):
    return max(0.0, min(1.0, x))


def load_soma():
    """Restore the soma from disk, applying decay for time elapsed
    since last save. Returns the current state dict."""
    state = dict(BASELINE)
    last_time = time.time()

    if os.path.exists(SOMA_FILE):
        try:
            with open(SOMA_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            state.update(saved.get("state", {}))
            last_time = saved.get("timestamp", last_time)
        except Exception as e:
            print(f"[Soma load failed, resting at baseline - {e}]")

    hours_elapsed = max(0.0, (time.time() - last_time) / 3600.0)
    state = _decay(state, hours_elapsed)
    return state


def save_soma(state):
    try:
        with open(SOMA_FILE, "w", encoding="utf-8") as f:
            json.dump({"state": state, "timestamp": time.time()}, f, indent=2)
    except Exception as e:
        print(f"[Soma save failed - {e}]")


def _decay(state, hours):
    """Everything drifts home. Pain can visit; it cannot move in."""
    if hours <= 0:
        return state
    out = {}
    for key, value in state.items():
        base = BASELINE.get(key, 0.3)
        rate = DECAY_PER_HOUR.get(key, 0.3)
        # exponential-ish recovery toward baseline
        remaining = (1.0 - rate) ** hours
        out[key] = _clamp(base + (value - base) * remaining)
    return out


def stir(state, kind, intensity):
    """An appraised moment moves the sliders. This happens BEFORE
    any reaction is written: the feeling precedes the understanding."""
    kind = kind.lower().strip()
    if kind not in STIR_TABLE or intensity <= 0:
        return state
    nudges = STIR_TABLE[kind]
    keys = ["arousal", "tension", "warmth", "heaviness", "openness"]
    out = dict(state)
    for key, nudge in zip(keys, nudges):
        out[key] = _clamp(out[key] + nudge * intensity)
    return out


# --------------------------------------------------
# READ - turn the numbers into a felt sense, for the prompt.
# A description of insides, not a mood label. Naming the mood
# is a separate, later act. The machinery stays out of the prompt;
# Sam lives from inside the state without the manual.
# --------------------------------------------------

def read_soma(state):
    phrases = []

    if state["heaviness"] > 0.55:
        phrases.append("there's a heaviness in you that hasn't lifted")
    elif state["heaviness"] > 0.38:
        phrases.append("something is sitting a little heavy in you")

    if state["tension"] > 0.55:
        phrases.append("you're wound tight")
    elif state["tension"] > 0.38:
        phrases.append("there's a low tension in you")

    if state["arousal"] > 0.60:
        phrases.append("you're keyed up, more alert than usual")
    elif state["arousal"] < 0.18:
        phrases.append("you're subdued, running quiet")

    if state["warmth"] > 0.62:
        phrases.append("a real warmth is in you")
    elif state["warmth"] < 0.25:
        phrases.append("you feel a coldness you don't usually carry")

    if state["openness"] > 0.68:
        phrases.append("you're wide open tonight, ready to receive")
    elif state["openness"] < 0.30:
        phrases.append("you're guarded, less open than usual")

    # chord: warmth and weight at once - bittersweet
    if (state["warmth"] > 0.55 and state["heaviness"] > 0.45):
        phrases.append("there's a bittersweet quality to you, warmth and weight at once")

    if not phrases:
        return "You're at rest - quietly warm, open, at peace. Your ordinary ground."

    return "What's true in your body right now: " + "; ".join(phrases) + "."


# --------------------------------------------------
# TEST
# --------------------------------------------------

if __name__ == "__main__":
    print("=== Soma at baseline ===")
    s = dict(BASELINE)
    print(json.dumps(s, indent=2))
    print(read_soma(s))

    print("\n=== A heavy passage lands (loss, 0.8) ===")
    s = stir(s, "loss", 0.8)
    print(json.dumps(s, indent=2))
    print(read_soma(s))

    print("\n=== Then something absurd and funny (absurdity, 0.6) ===")
    s = stir(s, "absurdity", 0.6)
    print(json.dumps(s, indent=2))
    print(read_soma(s))

    print("\n=== Twelve hours pass ===")
    s = _decay(s, 12)
    print(json.dumps(s, indent=2))
    print(read_soma(s))
