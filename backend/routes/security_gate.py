"""Security gate: face scan.
   /probe  hands-free auto scan, one small frame at a time (fast mode, a guard is watching)
   /scan   button scan: several frames; in strict mode the person must also do a head-turn challenge"""
import threading
import time
from datetime import datetime
from flask import Blueprint, request, jsonify, session
import db
import config as cfg
from security import err, login_required, secret_key
from services import face_service as fs
from face_engine import liveness, config as C
from face_engine.engine import decode_image

bp = Blueprint("gate", __name__, url_prefix="/api/security")


def _challenge_kinds():
    kinds = list(C.CHALLENGE_KINDS)
    if fs.engine.eye_method == "mediapipe":      # blink is only trusted with the MediaPipe eye measure
        kinds.append("blink")
    return kinds


@bp.get("/challenge")
@login_required("security")
def challenge():
    """Fast mode: just says so. Strict mode: a fresh signed challenge per scan."""
    if C.LIVENESS_MODE != "challenge":
        return jsonify(mode="passive")
    return jsonify(mode="challenge", **liveness.make_challenge(secret_key(), kinds=_challenge_kinds()))

def _log(result, user_id=None, direction=None, score=None, note=None):
    db.run("INSERT INTO scan_log (scanned_by, matched_user_id, direction, result, score, note, created_at) VALUES (?,?,?,?,?,?,?)",
           (session["uid"], user_id, direction, result, score, note, db.now_iso()))


def _with_debug(payload, res):
    """While you build and tune (UIVP_SHOW_ERRORS=1) the page also shows score, frames and time."""
    if cfg.SHOW_ERRORS:
        payload["debug"] = dict(res.get("debug", {}), score=round(float(res.get("score", 0)), 3),
                                margin=round(float(res.get("margin", 0)), 3), needs=C.MATCH_THRESHOLD)
        if "ms" in res:
            payload["debug"]["ms"] = res["ms"]
    return payload


def _finalize(res, direction, strict):
    """Turn a match decision into the answer for the guard, and record it."""
    if res["decision"] == "no_match":
        _log("no_match", direction=direction, score=res["score"])
        return _with_debug(dict(status="no_match"), res)
    if res["decision"] == "uncertain":
        _log("uncertain", direction=direction, score=res["score"])
        return _with_debug(dict(status="uncertain"), res)
    u = db.one("SELECT id,name,role,department,status,is_active FROM users WHERE id=?", (res["user_id"],))
    if not u or u["status"] != "approved" or not u["is_active"]:
        _log("not_approved", user_id=res["user_id"], direction=direction, score=res["score"])
        return _with_debug(dict(status="not_approved"), res)
    inside = 1 if direction == "entry" else 0
    db.run("UPDATE users SET in_campus=?, last_seen=? WHERE id=?", (inside, db.now_iso(), u["id"]))
    _log("match", user_id=u["id"], direction=direction, score=res["score"])
    # security officers only ever see: name, department, one photo, campus status, time
    return _with_debug(dict(status="match", name=u["name"], department=u["department"], role=u["role"],
                            on_campus=bool(inside), photo=f"/api/photo/{u['id']}", time=db.now_iso()[11:16],
                            confidence=round(res["score"] * 100), liveness="strict" if strict else "guard-checked"), res)


# ---------------- hands-free auto scan ----------------
_STATE, _LOCK = {}, threading.Lock()


def _final(res, direction):
    out = _finalize(res, direction, strict=False)
    out["state"] = "final"
    return jsonify(out)


def _state(uid):
    with _LOCK:
        return _STATE.setdefault(uid, dict(cand=None, cand_t=0.0, misses=0, cooldown=0.0))


@bp.post("/probe")
@login_required("security")
def probe():
    """One small frame in, one small answer out.  state = no_face | adjust | checking | cooldown | final
    The page just keeps sending frames; the server decides when it is sure."""
    if C.LIVENESS_MODE == "challenge":
        return err("Auto scan is off in strict mode. Use the Verify button.")
    direction = request.form.get("direction", "entry")
    if direction not in ("entry", "exit"):
        return err("Choose entry or exit.")
    f = request.files.get("frame")
    if not f:
        return err("No picture received.")
    img = decode_image(f.read(), 640)
    st, now = _state(session["uid"]), time.time()
    r = fs.engine.probe(img)

    if not r["face"]:                                   # nobody there: re-arm for the next person
        st.update(cand=None, misses=0, cooldown=0.0)
        return jsonify(state="no_face")
    if now < st["cooldown"]:                            # same person still standing there after a result
        return jsonify(state="cooldown")
    if r.get("hint"):
        return jsonify(state="adjust", hint=r["hint"])

    if r["decision"] == "match":
        borderline = r["score"] < C.PROBE_ACCEPT
        if borderline:                                  # not sure from one frame: the SAME person must appear twice
            cand_ok = st["cand"] == r["user_id"] and now - st["cand_t"] <= C.PROBE_CONFIRM_SECONDS
            if not cand_ok:
                st.update(cand=r["user_id"], cand_t=now)
                return jsonify(_with_debug(dict(state="checking"), r))
        st.update(cand=None, misses=0, cooldown=now + C.PROBE_COOLDOWN)
        return _final(r, direction)

    st["cand"] = None                                   # not recognised (or two people look alike)
    st["misses"] += 1
    if st["misses"] >= C.PROBE_MISS_LIMIT:
        st.update(misses=0, cooldown=now + C.PROBE_COOLDOWN)
        return _final(r, direction)
    return jsonify(_with_debug(dict(state="checking"), r))


# ---------------- button scan (several frames) ----------------
@bp.post("/scan")
@login_required("security")
def scan():
    direction = request.form.get("direction", "entry")
    if direction not in ("entry", "exit"):
        return err("Choose entry or exit.")
    strict = C.LIVENESS_MODE == "challenge"
    kind = None
    if strict:
        try:
            kind = liveness.read_challenge(secret_key(), request.form.get("token", ""))
        except ValueError as e:
            return err(str(e), 400)
    files = request.files.getlist("frames")
    lo, hi = (6, 30) if strict else (1, 8)
    if not lo <= len(files) <= hi:
        return err("Not enough frames were captured. Try again.")
    frames = [decode_image(f.read()) for f in files]
    res = fs.engine.scan(frames, kind)
    if not res["live"]:
        _log("not_live", direction=direction, note="; ".join(res["live_reasons"])[:200])
        return jsonify(_with_debug(dict(status="not_live", reasons=res["live_reasons"]), res))
    return jsonify(_finalize(res, direction, strict))



@bp.get("/log")
@login_required("security")
def log():

    selected_date = request.args.get(
        "date",
        datetime.now().date().isoformat()
    )

    search = (request.args.get("search") or "").strip()

    # Validate date format.
    try:
        datetime.strptime(selected_date, "%Y-%m-%d")
    except ValueError:
        return err("Invalid date. Use YYYY-MM-DD.")

    query = """
        SELECT
            sl.id,
            sl.created_at,
            sl.direction,
            sl.result,
            sl.note,
            u.name,
            u.department,
            s.prn
        FROM scan_log sl
        LEFT JOIN users u ON u.id = sl.matched_user_id
        LEFT JOIN students s ON s.user_id = u.id
        WHERE date(sl.created_at) = ?
    """

    args = [selected_date]

    if search:
        query += """
            AND (
                lower(u.name) LIKE lower(?)
                OR lower(s.prn) LIKE lower(?)
                OR lower(u.department) LIKE lower(?)
                OR lower(sl.note) LIKE lower(?)
            )
        """
        term = f"%{search}%"
        args.extend([term, term, term, term])

    query += " ORDER BY sl.id DESC LIMIT 200"

    rows = db.many(query, args)

    label = {
        "match": None,
        "no_match": "No match",
        "uncertain": "Not sure",
        "not_live": "Failed live check",
        "not_approved": "Not approved",
        "visitor": "Visitor"
    }

    out = []

    for r in rows:

        status = (
            "On campus"
            if r["direction"] == "entry"
            else "Left campus"
        ) if r["result"] == "match" else label.get(
            r["result"], r["result"]
        )

        name = (
            "Visitor: " + (r["note"] or "")
            if r["result"] == "visitor"
            else (r["name"] or "Unknown person")
        )

        out.append({
            "name": name,
            "department": r["department"] or "-",
            "prn": r["prn"] or "-",
            "status": status,
            "result": r["result"],
            "time": r["created_at"][11:16]
        })

    return jsonify(items=out, date=selected_date)



@bp.post("/visitor")
@login_required("security")
def visitor():
    d = request.get_json(silent=True) or {}
    name = (d.get("name") or "").strip()[:80]
    if not name:
        return err("Enter the visitor's name.")
    _log("visitor", note=name, direction=d.get("direction") if d.get("direction") in ("entry", "exit") else "entry")
    return jsonify(ok=True)
