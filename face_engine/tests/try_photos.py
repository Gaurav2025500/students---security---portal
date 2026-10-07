"""Try the REAL models on your own photos.
   python face_engine/tests/try_photos.py me1.jpg me2.jpg friend.jpg
Prints for each photo: face found?, quality, eyes open?, and how alike every pair of photos is.
Same person should score above 0.45; different people usually below 0.30."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import cv2
from face_engine.engine import FaceEngine

eng = FaceEngine(); eng._load()
print("Eye method:", eng.eye_method, "(install mediapipe for the strongest blink check)\n")
vecs = {}
from face_engine.quality import assess, explain
for path in sys.argv[1:]:
    img = cv2.imread(path)
    if img is None:
        print(path, "-> cannot read"); continue
    faces = eng._detector.detect(img)
    if not faces:
        print(path, "-> no face found"); continue
    f = faces[0]
    q = assess(img, f); e = eng._eyes.analyze(img, f)
    print(f"{path}: faces={len(faces)} size={q['size']}px blur={q['blur']:.0f} light={q['brightness']:.0f} "
          f"pose={q['pose']} eyes_open={e['is_open']} issues={explain(q['issues']) or 'none'}")
    vecs[path] = eng._embedder.embed(img, f)
names = list(vecs)
print()
for i in range(len(names)):
    for j in range(i + 1, len(names)):
        print(f"similarity {Path(names[i]).name} vs {Path(names[j]).name}: {float(vecs[names[i]] @ vecs[names[j]]):.3f}")
