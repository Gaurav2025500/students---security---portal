"""One object the backend talks to:
   FaceEngine.enroll(...)            registration
   FaceEngine.scan(...)              security gate: who is it (fast: 3 frames)
   FaceEngine.class_attendance(...)  faculty: class photos -> who is present
You can pass your own detector/embedder/eyes (used by the tests)."""
import time
from collections import Counter
import cv2
import numpy as np
from . import config as C
from . import enroll as _enroll
from . import liveness
from .gallery import Gallery
from .quality import assess_scan, explain, quality_weight, ISSUE_TEXT

MAX_SIDE = 1600


def decode_image(data: bytes, max_side=MAX_SIDE):
    """bytes -> BGR image (or None). Big photos are shrunk so scans stay fast; class photos keep more detail."""
    arr = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return None
    h, w = img.shape[:2]
    if max_side and max(h, w) > max_side:
        k = max_side / max(h, w)
        img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    return img


class FaceEngine:
    def __init__(self, detector=None, embedder=None, eyes=None):
        self._detector, self._embedder, self._eyes = detector, embedder, eyes
        self.gallery = Gallery()

    # parts are created on first use, so the web server starts fast
    def _load(self):
        if self._detector is None or self._embedder is None:
            from .models import ensure_models
            from .detector import FaceDetector
            from .embedder import FaceEmbedder
            yunet, sface = ensure_models()
            self._detector = self._detector or FaceDetector(yunet)
            self._embedder = self._embedder or FaceEmbedder(sface)
        if self._eyes is None:
            from .eyes import EyeAnalyzer
            self._eyes = EyeAnalyzer()

    def warmup(self):
        self._load()
        from .embedder import warmup
        if hasattr(self._embedder, "_rec"):
            warmup(self._embedder)

    @property
    def eye_method(self):
        self._load()
        return getattr(self._eyes, "method", "?")

    # ---------- registration ----------
    def enroll(self, images):
        self._load()
        return _enroll.enroll(self._detector, self._embedder, self._eyes, images)

    def find_duplicates(self, vectors, exclude_user=None):
        hits = {}
        for v in vectors:
            for uid, s in self.gallery.duplicates(v, exclude_user):
                hits[uid] = max(hits.get(uid, 0.0), s)
        return sorted(hits.items(), key=lambda x: -x[1])

    # ---------- security gate ----------
    def scan(self, frames, challenge_kind=None, allowed_users=None):
        """frames: BGR images from the camera (NOT mirrored).
        challenge_kind=None  -> FAST mode: ~3 frames, no action asked of the person (a guard is watching).
        challenge_kind=...   -> STRICT mode: many frames, the person must do the challenge (blink / turn head).
        Returns dict(live, live_reasons, decision, user_id, score, margin, debug)."""
        self._load()
        t0 = time.perf_counter()
        strict = challenge_kind is not None
        infos, cands, why = [], [], Counter()
        for img in frames:
            info = dict(face=False, yaw=0.0, open=False, closed=False, emb=None, thumb=None)
            if img is not None:
                faces = self._detector.detect(img)
                if not faces:
                    why["no_face"] += 1
                else:
                    f = faces[0]
                    if any(o.area > 0.5 * f.area for o in faces[1:]):
                        why["multiple_people"] += 1
                    else:
                        q = assess_scan(img, f)
                        x, y, w, h = f.box
                        crop = img[max(0, y):y + h, max(0, x):x + w]
                        if crop.size:
                            info.update(face=True, yaw=q["yaw"], thumb=cv2.resize(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), (64, 64)))
                            if challenge_kind == "blink":          # eye state is only needed for the blink challenge
                                e = self._eyes.analyze(img, f)
                                info.update(open=e["is_open"], closed=e["is_closed"])
                            if q["ok"]:
                                cands.append((quality_weight(q), img, f, info))
                            else:
                                for i in q["issues"]:
                                    why[i] += 1
            infos.append(info)

        # choose which frames to embed
        if strict:      # spread over the recording so a person swap half-way is noticed
            chosen = [cands[k] for k in np.linspace(0, len(cands) - 1, min(8, len(cands))).round().astype(int)] if cands else []
        else:           # fast: the best few frames
            chosen = sorted(cands, key=lambda t: -t[0])[:C.SCAN_EMBED_FRAMES]
        vecs, weights = [], []
        for wgt, img, f, info in chosen:
            info["emb"] = self._embedder.embed(img, f, tta=C.SCAN_TTA)
            vecs.append(info["emb"]); weights.append(wgt)

        live = liveness.evaluate(infos, challenge_kind) if strict else liveness.evaluate_passive(infos)
        debug = dict(frames=len(frames), used=len(vecs), issues=dict(why))
        out = dict(live=live["ok"], live_reasons=list(live["reasons"]), decision="no_match", user_id=None,
                   score=0.0, margin=0.0, debug=debug)
        if not vecs:
            top = why.most_common(1)[0][0] if why else "no_face"
            out["live"] = False
            out["live_reasons"] = explain([top]) or ["No clear face found."]
            debug["ms"] = round((time.perf_counter() - t0) * 1000)
            return out
        v = np.average(np.stack(vecs), axis=0, weights=weights)
        v /= np.linalg.norm(v) + 1e-9
        out.update(self.gallery.identify(v, only=allowed_users))
        out["vector"] = v
        debug["ms"] = round((time.perf_counter() - t0) * 1000)
        return out

    # ---------- hands-free auto scan: ONE small frame ----------
    def probe(self, img, allowed_users=None):
        """Look at one frame. Returns dict(face=False) when nobody is there, dict(face=True, hint=...) when the face is
        not usable yet (too small, blurry, two people), otherwise the match result for that frame. Needs no button press."""
        self._load()
        t0 = time.perf_counter()
        if img is None:
            return dict(face=False)
        faces = self._detector.detect(img, max_w=C.PROBE_DETECT_W)
        if not faces:
            return dict(face=False)
        f = faces[0]
        if any(o.area > 0.5 * f.area for o in faces[1:]):
            return dict(face=True, hint=ISSUE_TEXT["multiple_people"])
        q = assess_scan(img, f)
        if not q["ok"]:
            return dict(face=True, hint=ISSUE_TEXT.get(q["issues"][0], "Hold still and face the camera."), issues=q["issues"])
        vec = self._embedder.embed(img, f, tta=C.PROBE_TTA)
        res = self.gallery.identify(vec, only=allowed_users)
        res.update(face=True, hint=None, ms=round((time.perf_counter() - t0) * 1000))
        return res

    # ---------- class attendance ----------
    def class_attendance(self, images, allowed_users=None):
        """images: 1-6 class photos. Returns dict(present={user_id: score}, faces_found, unmatched, ms)."""
        self._load()
        t0 = time.perf_counter()
        present, found, matched = {}, 0, 0
        for img in images:
            if img is None:
                continue
            faces, base = self._detector.detect_group(img)
            faces = [f for f in faces if min(f.box[2], f.box[3]) >= C.MIN_FACE_PX_GROUP]
            found += len(faces)
            vecs = [self._embedder.embed(base, f, tta=C.GROUP_TTA) for f in faces]
            for fi, uid, score in self.gallery.match_group(vecs, only=allowed_users):
                matched += 1
                present[uid] = max(present.get(uid, 0.0), score)
        return dict(present=present, faces_found=found, unmatched=max(0, found - matched),
                    ms=round((time.perf_counter() - t0) * 1000))
