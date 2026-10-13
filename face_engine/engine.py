```python
"""One object the backend talks to:
   FaceEngine.enroll(...)            registration
   FaceEngine.scan(...)              security gate: who is it (fast: 3 frames)
   FaceEngine.class_attendance(...)  faculty: class photos -> who is present

You can pass your own detector/embedder/eyes (used by the tests).
"""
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
    """Decode bytes to a BGR image and resize oversized photos."""
    arr = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)

    if img is None:
        return None

    h, w = img.shape[:2]
    if max_side and max(h, w) > max_side:
        k = max_side / max(h, w)
        img = cv2.resize(
            img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA
        )

    return img


class FaceEngine:
    def __init__(self, detector=None, embedder=None, eyes=None):
        self._detector = detector
        self._embedder = embedder
        self._eyes = eyes
        self.gallery = Gallery()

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
        return _enroll.enroll(
            self._detector, self._embedder, self._eyes, images
        )

    def find_duplicates(self, vectors, exclude_user=None):
        hits = {}

        for vector in vectors:
            for uid, score in self.gallery.duplicates(
                vector, exclude_user
            ):
                hits[uid] = max(hits.get(uid, 0.0), score)

        return sorted(hits.items(), key=lambda item: -item[1])

    # ---------- security gate ----------
    def scan(self, frames, challenge_kind=None, allowed_users=None):
        """Identify a person from camera frames.

        Frames must be BGR images and not mirrored.
        challenge_kind=None uses passive liveness evaluation.
        A challenge_kind requests strict challenge evaluation.
        """
        self._load()
        t0 = time.perf_counter()
        strict = challenge_kind is not None

        infos = []
        candidates = []
        issues = Counter()

        for img in frames:
            info = {
                "face": False,
                "yaw": 0.0,
                "open": False,
                "closed": False,
                "emb": None,
                "thumb": None,
            }

            if img is not None:
                faces = self._detector.detect(img)

                if not faces:
                    issues["no_face"] += 1
                else:
                    face = faces[0]

                    if any(
                        other.area > 0.5 * face.area
                        for other in faces[1:]
                    ):
                        issues["multiple_people"] += 1
                    else:
                        quality = assess_scan(img, face)
                        x, y, w, h = face.box
                        crop = img[max(0, y):y + h, max(0, x):x + w]

                        if crop.size:
                            gray = cv2.cvtColor(
                                crop, cv2.COLOR_BGR2GRAY
                            )
                            info.update(
                                face=True,
                                yaw=quality["yaw"],
                                thumb=cv2.resize(gray, (64, 64)),
                            )

                            if challenge_kind == "blink":
                                eye_state = self._eyes.analyze(img, face)
                                info.update(
                                    open=eye_state["is_open"],
                                    closed=eye_state["is_closed"],
                                )

                            if quality["ok"]:
                                candidates.append(
                                    (
                                        quality_weight(quality),
                                        img,
                                        face,
                                        info,
                                    )
                                )
                            else:
                                for issue in quality["issues"]:
                                    issues[issue] += 1

            infos.append(info)

        # Select frames for embedding.
        if strict:
            if candidates:
                indexes = np.linspace(
                    0,
                    len(candidates) - 1,
                    min(8, len(candidates)),
                ).round().astype(int)
                chosen = [candidates[i] for i in indexes]
            else:
                chosen = []
        else:
            chosen = sorted(
                candidates, key=lambda item: -item[0]
            )[:C.SCAN_EMBED_FRAMES]

        vectors = []
        weights = []

        for weight, img, face, info in chosen:
            # embed() accepts (img, face); it does not accept tta=.
            info["emb"] = self._embedder.embed(img, face)
            vectors.append(info["emb"])
            weights.append(weight)

        live = (
            liveness.evaluate(infos, challenge_kind)
            if strict
            else liveness.evaluate_passive(infos)
        )

        debug = {
            "frames": len(frames),
            "used": len(vectors),
            "issues": dict(issues),
        }

        result = {
            "live": live["ok"],
            "live_reasons": list(live["reasons"]),
            "decision": "no_match",
            "user_id": None,
            "score": 0.0,
            "margin": 0.0,
            "debug": debug,
        }

        if not vectors:
            top_issue = (
                issues.most_common(1)[0][0]
                if issues
                else "no_face"
            )
            result["live"] = False
            result["live_reasons"] = (
                explain([top_issue]) or ["No clear face found."]
            )
            debug["ms"] = round(
                (time.perf_counter() - t0) * 1000
            )
            return result

        vector = np.average(
            np.stack(vectors), axis=0, weights=weights
        )
        vector /= np.linalg.norm(vector) + 1e-9

        result.update(
            self.gallery.identify(vector, only=allowed_users)
        )
        result["vector"] = vector
        debug["ms"] = round(
            (time.perf_counter() - t0) * 1000
        )

        return result

    # ---------- hands-free auto scan ----------
    def probe(self, img, allowed_users=None):
        """Evaluate one camera frame for hands-free scanning."""
        self._load()
        t0 = time.perf_counter()

        if img is None:
            return dict(face=False)

        faces = self._detector.detect(
            img, max_w=C.PROBE_DETECT_W
        )

        if not faces:
            return dict(face=False)

        face = faces[0]

        if any(
            other.area > 0.5 * face.area
            for other in faces[1:]
        ):
            return dict(
                face=True,
                hint=ISSUE_TEXT["multiple_people"],
            )

        quality = assess_scan(img, face)

        if not quality["ok"]:
            issue = quality["issues"][0]
            return dict(
                face=True,
                hint=ISSUE_TEXT.get(
                    issue, "Hold still and face the camera."
                ),
                issues=quality["issues"],
            )

        vector = self._embedder.embed(img, face)
        result = self.gallery.identify(
            vector, only=allowed_users
        )
        result.update(
            face=True,
            hint=None,
            ms=round((time.perf_counter() - t0) * 1000),
        )

        return result

    # ---------- class attendance ----------
    def class_attendance(self, images, allowed_users=None):
        """Identify registered people in 1-6 class photos."""
        self._load()
        t0 = time.perf_counter()

        present = {}
        faces_found = 0
        matched = 0

        for img in images:
            if img is None:
                continue

            faces, base = self._detector.detect_group(img)
            faces = [
                face for face in faces
                if min(face.box[2], face.box[3]) >= C.MIN_FACE_PX_GROUP
            ]

            faces_found += len(faces)

            # embed() accepts (img, face); it does not accept tta=.
            vectors = [
                self._embedder.embed(base, face)
                for face in faces
            ]

            for _, user_id, score in self.gallery.match_group(
                vectors, only=allowed_users
            ):
                matched += 1
                present[user_id] = max(
                    present.get(user_id, 0.0), score
                )

        return {
            "present": present,
            "faces_found": faces_found,
            "unmatched": max(0, faces_found - matched),
            "ms": round((time.perf_counter() - t0) * 1000),
        }
```
