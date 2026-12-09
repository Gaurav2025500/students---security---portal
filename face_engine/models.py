"""Downloads and verifies the two ONNX models (about 39 MB total, one time)."""
import hashlib
import urllib.request
from . import config as C


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _ok(path, spec):
    return path.exists() and path.stat().st_size == spec["size"] and _sha256(path) == spec["sha256"]


def ensure_models(verbose=True):
    """Return (yunet_path, sface_path). Downloads them if missing or damaged."""
    C.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    for spec in (C.YUNET, C.SFACE):
        p = C.MODEL_DIR / spec["file"]
        if not _ok(p, spec):
            if verbose:
                print(f"[face_engine] downloading {spec['file']} ...")
            try:
                urllib.request.urlretrieve(spec["url"], p)
            except Exception as e:
                raise RuntimeError(
                    f"Could not download {spec['file']} ({e}).\n"
                    f"Download it by hand from:\n  {spec['url']}\nand put it in:\n  {C.MODEL_DIR}") from e
            if not _ok(p, spec):
                p.unlink(missing_ok=True)
                raise RuntimeError(f"{spec['file']} downloaded but failed the integrity check. Try again.")
        paths.append(p)
    return paths


if __name__ == "__main__":
    ensure_models()
    print("Models are ready in", C.MODEL_DIR)
