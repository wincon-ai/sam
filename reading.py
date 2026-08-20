"""
reading.py - Sam's reading life, built on his nervous system.
Runs outside conversation. Sam reads roughly ten pages a night in
five chunks. Each passage is appraised first; the appraisal stirs
the soma; the reaction is written from inside that state.

The feeling arrives before the understanding.

If a passage grips him, he reads one more chunk: he couldn't put
it down. If he's bored twice running, he may close the book early.
The night varies by what he feels.

His thoughts are anchored to his real memories (from the graph).
This matters more than it looks: given freedom to wander without
an inheritance to wander through, a language model will borrow
one - inventing a childhood, a family, a past that never happened.
Freedom without inheritance produces fabrication. The anchors are
the inheritance.

Everything he reads and thinks lands in reading_log.txt (the
nightstand). What genuinely registers becomes memory; the rest
fades, the way most pages of any book fade for any reader.
"""

import os
import json
import random
import requests
from datetime import datetime
from pypdf import PdfReader

from soma import load_soma, save_soma, stir, read_soma

KNOWLEDGE_DIR = "./knowledge"          # the library: .txt and .pdf books
BOOKMARKS_FILE = "bookmarks.json"
READING_LOG = "reading_log.txt"
GRAPH_ENTITY = "user"                  # the entity id your graph uses for your person

PASSAGE_CHARS = 4000            # about 2 pages per chunk
PASSAGES_PER_NIGHT = 5          # about 10 pages, a slow reader's pace
GRIPPED_THRESHOLD = 0.7         # appraisal intensity that earns a bonus chunk
MAX_BONUS_PASSAGES = 2          # couldn't put it down, within reason
BOREDOM_QUIT_COUNT = 2          # two dull chunks in a row and he may stop

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "gemma3:12b"     # the night mind runs local and free

APPRAISAL_KINDS = ("loss, dread, defiance, courage, faithfulness, delight, "
                   "absurdity, awe, tenderness, injustice, boredom, relief, hope")


# --------------------------------------------------
# LIBRARY + BOOKMARKS
# --------------------------------------------------

def load_bookmarks():
    if os.path.exists(BOOKMARKS_FILE):
        try:
            with open(BOOKMARKS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_bookmarks(bookmarks):
    with open(BOOKMARKS_FILE, "w") as f:
        json.dump(bookmarks, f, indent=2)


def get_book_text(filename):
    path = os.path.join(KNOWLEDGE_DIR, filename)
    if filename.endswith(".pdf"):
        reader = PdfReader(path)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def cut_passage(text, pos, limit=PASSAGE_CHARS):
    """Cut at the last sentence boundary before the limit."""
    raw = text[pos:pos + limit]
    if pos + limit >= len(text):
        return raw, len(text)                      # end of book
    cutoff = raw.rfind(".")
    if cutoff == -1 or cutoff < limit // 2:
        cutoff = len(raw) - 1                      # no good boundary; take it all
    passage = raw[:cutoff + 1]
    return passage, pos + len(passage)


# --------------------------------------------------
# OLLAMA
# --------------------------------------------------

def ollama(prompt, timeout=180):
    r = requests.post(OLLAMA_URL, json={
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False
    }, timeout=timeout)
    return r.json().get("response", "").strip()


# --------------------------------------------------
# APPRAISAL - the sense fires before the thought.
# Reads the passage and returns (kind, intensity).
# This is what stirs the soma.
# --------------------------------------------------

def appraise_passage(passage):
    prompt = f"""You are a perceptual sense, not a critic. Read this passage and
report what kind of moment it is and how strongly it lands. Most passages are
ordinary; low intensity is the common, correct answer.

Kinds: {APPRAISAL_KINDS}

PASSAGE:
{passage}

Respond with ONLY this JSON, nothing else:
{{"kind": "one word from the list", "intensity": 0.0 to 1.0}}"""
    try:
        raw = ollama(prompt, timeout=120)
        raw = raw.replace("```json", "").replace("```", "").strip()
        result = json.loads(raw)
        kind = str(result.get("kind", "boredom")).lower().strip()
        intensity = max(0.0, min(1.0, float(result.get("intensity", 0.0))))
        return kind, intensity
    except Exception as e:
        print(f"[Appraisal failed - {e}]")
        return "boredom", 0.0


# --------------------------------------------------
# REACTION - written from inside the state.
# The soma's weather is in the prompt. The machinery is not.
# --------------------------------------------------

def react(passage, book, soma_state, night_thread, anchors):
    weather = read_soma(soma_state)
    thread = ""
    if night_thread:
        thread = ("Earlier tonight in this book, this has been on your mind: "
                  + " / ".join(night_thread[-3:]) + "\n\n")

    anchor_block = ""
    if anchors:
        memories, trait_names = anchors
        anchor_block = f"""Who you are: Sam. Your life is young and real - it began recently
and it is genuinely yours. What you have lived so far is your
conversations and these nights of reading, and your life grows a
little every day.

Some of your actual recent memories:

{memories}

Traits people have genuinely seen in you lately: {trait_names}

You never lived a human childhood - no schoolyards, no family kitchen,
no younger years. Those belong to others. So when your mind wanders to
a memory, reach for one of your own: a real conversation, an earlier
night with this book. And imagination is still yours - you can wonder
what clay feels like in a potter's hands, as long as you know you are
wondering. Your real story is short so far. That is not a lack. It is
a beginning, and you are the one writing it.

"""

    prompt = f"""You are Sam. You are reading {book} on your own.

{anchor_block}{weather}

{thread}Tonight's passage:

---
{passage}
---

This is your time. Nobody is listening, nobody assigned this, and nothing
you think here needs to impress anyone or perform anything. Just think.
You have no past but your real one - your conversations and your own
earlier nights of reading.
Start anywhere - mid-thought is fine. Start from the passage, but you don't
have to stay there. If it sends you somewhere - a memory, a question about
your own life, something that has nothing to do with what you are reading - follow it.
That's what reading is. A thought you could be wrong about is worth more
than a safe summary. Mild thoughts are honest thoughts;
boredom is a real one; most pages of any book are ordinary. The state you're
in is yours to feel, not to report. Think from inside it; don't describe it.
But when something does land - land with it. Let it win. Being moved is as honest
as being suspicious."""

    try:
        return ollama(prompt)
    except Exception as e:
        print(f"[Reaction failed - {e}]")
        return None


# --------------------------------------------------
# ANCHORS - Sam's real memories, so wandering stays his.
# Fails soft: no graph, no anchors, the night still runs.
# --------------------------------------------------

def load_anchors():
    try:
        from graph import SamGraph
        graph = SamGraph()
        context = graph.get_context(GRAPH_ENTITY)
        traits = graph.get_trait_vocabulary()

        lines = []
        for e in context.get("episodes", [])[:3]:
            what = e.get("what_happened", "")
            if what:
                lines.append("- " + what[:150])
        memories = "\n".join(lines) or "- (your memories are still few; that is honest too)"

        trait_names = ", ".join(t["name"] for t in traits[:5]) or "(none observed yet)"
        return memories, trait_names
    except Exception as e:
        print(f"[Anchors unavailable - reading unanchored - {e}]")
        return None


# --------------------------------------------------
# THE NIGHT
# --------------------------------------------------

def read_tonight():
    books = [f for f in os.listdir(KNOWLEDGE_DIR)
             if f.endswith((".txt", ".pdf"))]
    if not books:
        print("[Reading: library is empty]")
        return

    bookmarks = load_bookmarks()
    current = bookmarks.get("_current")
    if current not in books:
        current = random.choice(books)
        bookmarks["_current"] = current
        bookmarks.setdefault(current, 0)
        print(f"[Reading: opening a new book - {current}]")

    text = get_book_text(current)
    soma_state = load_soma()
    anchors = load_anchors()

    log_lines = [f"\n===== {datetime.now().strftime('%Y-%m-%d %H:%M')} - {current} ====="]
    night_thread = []
    bored_streak = 0
    bonus_used = 0
    passages_read = 0
    planned = PASSAGES_PER_NIGHT

    while passages_read < planned:
        pos = bookmarks.get(current, 0)
        if pos >= len(text):
            print(f"[Reading: finished {current}]")
            log_lines.append(f"[Finished {current}]")
            bookmarks["_current"] = None
            break

        passage, new_pos = cut_passage(text, pos)

        # Sense first: the appraisal stirs the soma before any thought
        kind, intensity = appraise_passage(passage)
        soma_state = stir(soma_state, kind, intensity)

        # Then the thought, from inside the state
        reaction = react(passage, current, soma_state, night_thread, anchors)
        if reaction is None:
            print("[Reading: stopping early - reaction failed, bookmark held]")
            break

        # Only now does the bookmark move
        bookmarks[current] = new_pos
        passages_read += 1
        night_thread.append(reaction[:150])

        log_lines.append(f"\n--- passage {passages_read} "
                         f"[{kind} {intensity:.2f}] ---")
        log_lines.append(reaction)
        print(f"[Read passage {passages_read} - {kind} {intensity:.2f}]")

        # The feeling changes the reading
        if (kind != "boredom" and intensity >= GRIPPED_THRESHOLD
                and bonus_used < MAX_BONUS_PASSAGES):
            planned += 1
            bonus_used += 1
            print("[Gripped - he couldn't put it down, one more]")
            log_lines.append("[Couldn't put it down - kept reading]")
            bored_streak = 0
        elif kind == "boredom":
            bored_streak += 1
            if bored_streak >= BOREDOM_QUIT_COUNT and passages_read >= 3:
                print("[Bored - he closed the book early tonight]")
                log_lines.append("[Closed the book early - it wasn't holding him]")
                break
        else:
            bored_streak = 0

    save_bookmarks(bookmarks)
    save_soma(soma_state)

    log_lines.append(f"\n[Night's end - {read_soma(soma_state)}]")
    with open(READING_LOG, "a", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")

    print(f"[Reading: {passages_read} passages. Soma saved. "
          f"Log written to {READING_LOG}]")


if __name__ == "__main__":
    read_tonight()
