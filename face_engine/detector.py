"""Step 1 - find faces. Uses YuNet, which returns a face box plus 5 landmarks:
right eye, left eye, nose tip, right mouth corner, left mouth corner."""
import threading
from dataclasses import dataclass, field
import cv2
import numpy as np
from . import config as C


@dataclass
class Face:
    box: tuple                 # (x, y, w, h) in the coordinates of the photo you passed in
    lm: np.ndarray             # 5x2 landmarks, same coordinates as box
    score: float
    row: np.ndarray            # raw 15-number detector row, in the coordinates of `src`
    src: object = field(default=None, repr=False)  # image `row` belongs to (set for tiled class photos)

    @property
    def area(self):
        return self.box[2] * self.box[3]


class FaceDetector:
    def __init__(self, model_path):
        self._det = cv2.FaceDetectorYN.create(str(model_path), "", (320, 320), C.DETECT_SCORE, C.NMS_IOU, 5000)
        self._lock = threading.Lock()

    def _raw(self, img, score):
        h, w = img.shape[:2]
        with self._lock:
            self._det.setInputSize((w, h))
            self._det.setScoreThreshold(float(score))
            _, rows = self._det.detect(img)
        return [] if rows is None else [np.asarray(r, dtype=np.float32) for r in rows]

    @staticmethod
    def _to_face(row, src=None, offset=(0, 0), scale=1.0):
        x, y, w, h = row[:4]
        lm = row[4:14].reshape(5, 2)
        ox, oy = offset
        box = (int(round(x / scale + ox)), int(round(y / scale + oy)), int(round(w / scale)), int(round(h / scale)))
        lm = lm / scale + np.array([ox, oy], dtype=np.float32)
        return Face(box=box, lm=lm.astype(np.float32), score=float(row[14]), row=row, src=src)

    def detect(self, img, score=None, max_w=None):
        """Faces in one photo, biggest first. With max_w the search runs on a smaller copy (much faster);
        the returned boxes and landmarks are still in the coordinates of the photo you passed in."""
        thr = C.DETECT_SCORE if score is None else score
        H, W = img.shape[:2]
        if max_w and W > max_w:
            k = max_w / float(W)
            small = cv2.resize(img, (max_w, max(1, int(round(H * k)))), interpolation=cv2.INTER_AREA)
            faces = []
            for r in self._raw(small, thr):
                r = r.copy()
                r[:14] = r[:14] / k
                faces.append(self._to_face(r))
        else:
            faces = [self._to_face(r) for r in self._raw(img, thr)]
        return sorted(faces, key=lambda f: -f.area)

    @staticmethod
    def _starts(total, size, overlap):
        if total <= size:
            return [0]
        step = max(1, int(size * (1 - overlap)))
        s = list(range(0, total - size, step))
        s.append(total - size)
        return s

    def detect_group(self, img):
        """Class photo. Pass 1: the whole photo shrunk (close, big faces). Pass 2: overlapping tiles at the photo's
        NATIVE resolution (small faces at the back keep all their detail). Duplicates are merged."""
        H, W = img.shape[:2]
        found = []
        k = min(1.0, C.GROUP_FULL_SIDE / max(H, W))
        small = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1.0 else img
        for r in self._raw(small, C.GROUP_DETECT_SCORE):
            r = r.copy()
            r[:14] = r[:14] / k                      # back to native-photo coordinates
            found.append(self._to_face(r, src=img))
        if max(H, W) > 1400:
            for oy in self._starts(H, C.GROUP_TILE_H, C.GROUP_OVERLAP):
                for ox in self._starts(W, C.GROUP_TILE_W, C.GROUP_OVERLAP):
                    tile = img[oy:oy + C.GROUP_TILE_H, ox:ox + C.GROUP_TILE_W]
                    for r in self._raw(tile, C.GROUP_DETECT_SCORE):
                        found.append(self._to_face(r, src=tile, offset=(ox, oy)))
        if not found:
            return [], img
        boxes = [list(f.box) for f in found]
        scores = [f.score for f in found]
        keep = cv2.dnn.NMSBoxes(boxes, scores, C.GROUP_DETECT_SCORE, 0.35)
        keep = np.array(keep).reshape(-1).tolist()
        return [found[i] for i in keep], img


