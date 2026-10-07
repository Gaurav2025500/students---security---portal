"""Face + eye engine for the campus identity system.

Pipeline:  photo -> detector (face box + 5 landmarks incl. both eyes)
                 -> quality check -> eye check -> embedder (128-d vector)
                 -> gallery match.   Scanning also runs a liveness challenge.
"""
from .engine import FaceEngine  # noqa: F401
