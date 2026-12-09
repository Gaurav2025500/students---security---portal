"""Step 2 - is this photo good enough to trust? Checks size, blur, light, glare, head turn."""
import cv2
import numpy as np
from . import config as C

ISSUE_TEXT = {
    "no_face": "No face found. Look at the camera.",
    "multiple_people": "More than one person is in the photo.",
    "face_too_small": "Move closer to the camera.",
    "blurry": "The photo is blurry. Hold still and try again.",
    "too_dark": "Too dark. Face a light.",
    "too_bright": "Too bright. Avoid strong light behind or on your face.",
    "glare": "Glare on the face. Move away from the direct light.",
    "head_turned": "Your head is turned too far.",
    "face_cut_off": "Your whole face must be inside the photo.",
    "eyes_closed": "Keep both eyes open.",
    "unreadable_image": "This file is not a readable photo.",
}


def yaw_ratio(lm):
    """Head turn estimate: how far the nose sits from the middle of the eyes,
    divided by the eye distance. 0 = facing the camera.
    Positive = nose toward the right side of the (unmirrored) photo = person turned to THEIR left."""
    re, le, nose = lm[0], lm[1], lm[2]
    eye_d = float(np.linalg.norm(le - re)) + 1e-6
    mid = (re + le) / 2.0
    return float((nose[0] - mid[0]) / eye_d)


def pose_label(yaw):
    if abs(yaw) < C.YAW_FRONT:
        return "front"
    return "left" if yaw > 0 else "right"


def _assess(img, face, min_px, blur_min, bright_min, bright_max, glare_max, max_yaw):
    H, W = img.shape[:2]
    x, y, w, h = face.box
    issues = []
    if min(w, h) < min_px:
        issues.append("face_too_small")
    if x < -0.08 * w or y < -0.08 * h or x + w > W + 0.08 * w or y + h > H + 0.08 * h:
        issues.append("face_cut_off")
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 - x0 < 8 or y1 - y0 < 8:
        return dict(ok=False, issues=issues + ["face_cut_off"], blur=0.0, brightness=0.0, glare=0.0, yaw=0.0, size=min(w, h), pose="front")
    g = cv2.resize(cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY), (112, 112))
    blur = float(cv2.Laplacian(g, cv2.CV_64F).var())
    bright = float(g.mean())
    glare = float((g > 245).mean())
    yaw = yaw_ratio(face.lm)
    if blur < blur_min:
        issues.append("blurry")
    if bright < bright_min:
        issues.append("too_dark")
    if bright > bright_max:
        issues.append("too_bright")
    if glare > glare_max:
        issues.append("glare")
    if abs(yaw) > max_yaw:
        issues.append("head_turned")
    return dict(ok=not issues, issues=issues, blur=blur, brightness=bright, glare=glare, yaw=yaw,
                size=min(w, h), pose=pose_label(yaw))


def assess(img, face, min_px=C.MIN_FACE_PX):
    """Strict check used at REGISTRATION: the stored template must be good."""
    return _assess(img, face, min_px, C.BLUR_MIN, C.BRIGHT_MIN, C.BRIGHT_MAX, C.GLARE_MAX, C.MAX_ABS_YAW)


def assess_scan(img, face):
    """Gentler check used at the GATE: video frames are softer, and a missed scan is worse than a soft frame."""
    return _assess(img, face, C.SCAN_MIN_FACE_PX, C.SCAN_BLUR_MIN, C.SCAN_BRIGHT_MIN, C.SCAN_BRIGHT_MAX,
                   C.SCAN_GLARE_MAX, C.SCAN_MAX_ABS_YAW)


def quality_weight(q):
    """Bigger and sharper faces count more when several frames are averaged."""
    return 0.15 + min(q["size"], 220) / 220.0 * min(q["blur"], 120.0) / 120.0


def explain(issues):
    return [ISSUE_TEXT.get(i, i) for i in issues]
