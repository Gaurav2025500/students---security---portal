"""Fake detector / embedder / eyes used by the tests (no models needed).
A fake photo is a flat square: grey level = 100 + person id, and a few special pixels carry head turn and eye state."""
import numpy as np
from face_engine.detector import Face

rng = np.random.default_rng(7)


def person_vec(pid, noise=0.12):
    base = np.random.default_rng(pid).normal(size=128).astype(np.float32)
    v = base + noise * rng.normal(size=128).astype(np.float32)
    return v / np.linalg.norm(v)


class FakeDetector:
    """Image = flat grey square. Pixel value 0..255 = person id. Row 0 of pixels carries yaw and eye state."""
    def detect(self, img, score=None):
        h, w = img.shape[:2]
        if img[h // 2, w // 2, 0] == 0:
            return []
        yaw = (int(img[0, 0, 1]) - 100) / 100.0            # stored in green channel of pixel (0,0)
        re, le = np.array([w * .35, h * .4]), np.array([w * .65, h * .4])
        nose = np.array([w * .5 + yaw * (w * .3), h * .55])
        lm = np.array([re, le, nose, [w * .4, h * .75], [w * .6, h * .75]], dtype=np.float32)
        row = np.concatenate([[0, 0, w, h], lm.reshape(-1), [0.99]]).astype(np.float32)
        return [Face(box=(0, 0, w, h), lm=lm, score=0.99, row=row)]


class FakeEmbedder:
    def embed(self, img, face):
        return person_vec(int(img[img.shape[0] // 2, img.shape[1] // 2, 0]) - 100, noise=0.10)


class FakeEyes:
    method = "fake"
    def analyze(self, img, face):
        closed = int(img[0, 1, 2]) == 255                  # red channel of pixel (0,1)
        return dict(left=0.0 if closed else 0.3, right=0.0 if closed else 0.3, mean=0.0 if closed else 0.3,
                    method="fake", is_open=not closed, is_closed=closed)


def make_img(pid, yaw=0.0, closed=False, size=240, seed=0):
    """Fake photo: grey level = 100 + person id (bright enough to pass the quality gate)."""
    v = 100 + pid
    img = np.full((size, size, 3), v, np.uint8)
    img[::6, ::6] = (v, 60, 200)                            # texture so the photo counts as sharp
    noise = np.random.default_rng(seed).integers(0, 40, (size, size), dtype=np.uint8)
    img[:, :, 2] = np.clip(img[:, :, 2].astype(int) + noise // 3, 1, 254)   # per-frame change = "movement"
    img[size // 2, size // 2] = (v, 120, 120)
    img[0, 0, 1] = int(100 + yaw * 100)                     # head turn
    img[0, 1, 2] = 255 if closed else 0                     # eyes closed flag
    return img



class GroupDetector(FakeDetector):
    def detect_group(self, img):
        faces = []
        for i, pid in enumerate([42, 43, 90]):
            lm = np.array([[10, 10], [20, 10], [15, 15], [11, 20], [19, 20]], np.float32)
            f = Face(box=(i * 50, 0, 40, 40), lm=lm, score=.9, row=np.zeros(15, np.float32), src=make_img(pid))
            faces.append(f)
        return faces, img

class SrcEmbedder:
    def embed(self, img, face):
        return person_vec(int(face.src[face.src.shape[0] // 2, face.src.shape[1] // 2, 0]) - 100, noise=0.1)

