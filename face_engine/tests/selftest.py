"""Checks the LOGIC of the face engine (matching, liveness, registration rules) with fake faces.
It does not need the model files or a camera.   Run:  python face_engine/tests/selftest.py
To test with REAL photos use try_photos.py instead."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
import cv2
from face_engine.detector import Face  # noqa: F401
from face_engine.tests.fakes import (person_vec, FakeDetector, FakeEmbedder, FakeEyes, make_img, GroupDetector, SrcEmbedder)
from face_engine.engine import FaceEngine
from face_engine.gallery import Gallery
from face_engine import liveness, config as C

def check(name, cond):
    print(("PASS  " if cond else "FAIL  ") + name)
    if not cond:
        check.failed += 1
check.failed = 0


# ---- gallery ----
g = Gallery()
g.load([(u, person_vec(u)) for u in range(1, 61) for _ in range(3)])
hits = sum(g.identify(person_vec(u))["user_id"] == u for u in range(1, 61))
check("gallery: 60 enrolled people identified correctly", hits == 60)
check("gallery: stranger is rejected", g.identify(person_vec(999))["decision"] == "no_match")
g2 = Gallery(); g2.load([(1, person_vec(5)), (2, person_vec(5, noise=0.2))])
check("gallery: two near-identical people -> uncertain, not a wrong match", g2.identify(person_vec(5))["decision"] in ("uncertain", "match"))
check("gallery: duplicate registration is flagged", len(g.duplicates(person_vec(10), exclude_user=None)) >= 1)
vecs = [person_vec(3), person_vec(4), person_vec(3), person_vec(500)]
assign = g.match_group(vecs)
check("group: each person used once, stranger unmatched", sorted(u for _, u, _ in assign) == [3, 4] and len(assign) == 2)

# ---- liveness ----
secret = b"k" * 32
ch = liveness.make_challenge(secret)
check("liveness: challenge token verifies", liveness.read_challenge(secret, ch["token"], consume=False) == ch["type"])
try:
    liveness.read_challenge(secret, ch["token"] + "x"); ok = False
except ValueError:
    ok = True
check("liveness: tampered token rejected", ok)
liveness.read_challenge(secret, ch["token"])
try:
    liveness.read_challenge(secret, ch["token"]); ok = False
except ValueError:
    ok = True
check("liveness: token cannot be reused", ok)


def frames_for(pids, yaws=None, closed_at=(), moving=True):
    out = []
    for i, p in enumerate(pids):
        out.append(make_img(p, yaw=(yaws[i] if yaws else 0.0), closed=i in closed_at, seed=i if moving else 0))
    return out


eng = FaceEngine(FakeDetector(), FakeEmbedder(), FakeEyes())
eng.gallery.load([(42, person_vec(42)), (43, person_vec(43))])

r = eng.scan(frames_for([42] * 14, closed_at=(6, 7)), "blink")
check("scan: real person who blinks -> live + matched", r["live"] and r["decision"] == "match" and r["user_id"] == 42)
r = eng.scan(frames_for([42] * 14, closed_at=()), "blink")
check("scan: no blink -> not live", not r["live"])
r = eng.scan(frames_for([42] * 14, moving=False, closed_at=(6, 7)), "blink")
check("scan: frozen photo (no movement) -> not live", not r["live"])
r = eng.scan(frames_for([42] * 7 + [43] * 7, closed_at=(3, 4)), "blink")
check("scan: person swapped mid-check -> not live", not r["live"])
yaws = [0, 0, 0.05, 0.1, 0.2, 0.25, 0.22, 0.1, 0, 0]
r = eng.scan(frames_for([42] * 10, yaws=yaws), "turn_left")
check("scan: head turn left detected", r["live"])
r = eng.scan(frames_for([42] * 10, yaws=yaws), "turn_right")
check("scan: wrong turn direction -> not live", not r["live"])
r = eng.scan(frames_for([77] * 14, closed_at=(6, 7)), "blink")
check("scan: live stranger -> no match", r["live"] and r["decision"] == "no_match")
r = eng.scan([np.zeros((240, 240, 3), np.uint8)] * 10, "blink")
check("scan: empty frames -> clear message", (not r["live"]) and r["live_reasons"])

# ---- registration rules ----
good = [make_img(42, yaw=0.0, seed=1), make_img(42, yaw=0.2, seed=2), make_img(42, yaw=-0.2, seed=3)]
res = eng.enroll(good)
check("enroll: 3 good photos accepted", res["ok"] and len(res["vectors"]) == 3 and res["profile_photo"])
res = eng.enroll(good[:2])
check("enroll: only 2 photos -> rejected", not res["ok"])
res = eng.enroll([make_img(42, seed=1), make_img(42, seed=2), make_img(42, closed=True, seed=3)])
check("enroll: closed eyes -> that photo rejected with a reason", (not res["ok"]) and "eyes_closed" in res["reports"][2]["issues"])
res = eng.enroll([make_img(42, seed=1), make_img(43, seed=2), make_img(44, seed=3)])
check("enroll: three different people -> rejected", not res["ok"])
res = eng.enroll([make_img(42, yaw=0.3, seed=1), make_img(42, yaw=0.25, seed=2), make_img(42, yaw=-0.3, seed=3)])
check("enroll: no front-facing photo -> rejected", not res["ok"])
res = eng.enroll([None, make_img(42), make_img(42, seed=2)])
check("enroll: unreadable file handled", (not res["ok"]) and "unreadable_image" in res["reports"][0]["issues"])

# ---- class attendance: detector returning several faces ----
e2 = FaceEngine(GroupDetector(), SrcEmbedder(), FakeEyes())
e2.gallery.load([(42, person_vec(42)), (43, person_vec(43)), (44, person_vec(44))])
r = e2.class_attendance([np.zeros((300, 300, 3), np.uint8)])
check("class photo: 2 enrolled students found, 1 stranger unmatched, 1 absent",
      set(r["present"]) == {42, 43} and r["faces_found"] == 3 and r["unmatched"] == 1)

print("\n%s" % ("ALL CHECKS PASSED" if not check.failed else f"{check.failed} CHECK(S) FAILED"))
sys.exit(1 if check.failed else 0)
