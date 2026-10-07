# VIT Pune Student Security System

Face-based identity check for one campus (VIT Pune): students register themselves, the HOD approves, security scans faces at the gate, faculty take class attendance from 2-3 photos.

## Start it (3 steps)

1. **Install Python 3.10 - 3.12** (python.org, tick "Add to PATH").
2. **Open this folder in VS Code** (File > Open Folder > `sequrity_portal_system`).
3. **Windows:** double-click `start_windows.bat`.  **Mac/Linux:** `sh start_mac_linux.sh`.
   (Or in the VS Code terminal: `pip install -r requirements.txt` then press **F5** / run `python backend/run.py`.)
**Do not install `mediapipe`.** It replaces OpenCV with a different build and breaks the eye check. The project does not need it.

Then open **http://localhost:5000** in Chrome. Use `localhost` (not an IP address), because browsers only allow the camera on `localhost` or `https`.

The first start downloads the two face models (about 39 MB) once. It needs internet that one time.

### First-run accounts (change the passwords!)
| Role | Sign in with | Password |
|---|---|---|
| HOD | `hod@vit.edu` (Admin tab) | `Hod@12345` |
| Faculty | `faculty@vit.edu` (Admin tab) | `Faculty@123` |
| Security | `security@vit.edu` (Admin tab) | `Security@123` |

Students register themselves on the site. While you develop, the e-mail code is shown on the screen and printed in the terminal.

## Folders

```
sequrity_portal_system/
  frontend/      the website (phone-style screens): auth, student, security, faculty, hod
  backend/       Flask server: app.py, config.py, routes/, services/, tests/
  database/      schema.sql (all tables), useful_queries.sql, campus.db (created on first run)
  face_engine/   ALL face + eye algorithms (detector, quality, eyes, embedder, liveness, enroll, gallery)
```
Change college name, e-mail domain (`vit.edu`), departments and years in `backend/config.py`.
Contact-us link: edit the Google Form link in `frontend/auth/login.html`.

## How the face + eye system works

| Step | File | What it does |
|---|---|---|
| 1 Detect | `detector.py` | YuNet finds the face and 5 points (both eyes, nose, mouth). Class photos are also scanned in 4 enlarged tiles so faces at the back are found. |
| 2 Quality | `quality.py` | Rejects photos that are too small, blurry, dark, glary, cut off or turned away, and says why. |
| 3 Eyes | `eyes.py` | OpenCV eye detector on the eye area found by the face detector (open / closed / blink). If you ever add MediaPipe yourself, it is used automatically for a stricter Eye Aspect Ratio check. Registration needs open eyes. |
| 4 Embed | `embedder.py` | SFace turns the aligned face into 128 numbers. The mirrored face is averaged in for stability. |
| 5 Enroll | `enroll.py` | 3 to 5 photos must be good, show the same person, and include a front view. Vectors are stored **encrypted**. |
| 6 Liveness | `liveness.py` | Server picks a random challenge (blink or turn head). Checks: face present, same person all along, real movement, challenge done, one-time token. |
| 7 Match | `gallery.py` | One matrix multiply against everyone enrolled. Needs a score of at least 0.45 AND a clear gap to the second-best person, otherwise "not sure". |

A gate scan = 24 small frames over 2.5 seconds, checked on the server in well under a second for 200 students.
Tune numbers in `face_engine/config.py`.

**Eyes:** real iris recognition needs infrared hardware, so it is not claimed. The eye check here is the blink / open-eye test, plus the face vector already contains the eye area.

## Check that it works

* `python face_engine/tests/selftest.py` - face rules with fake faces (no models needed).
* `python backend/tests/test_api.py` - whole backend flow: register, approve, attendance, gate scan, permissions.
* `python face_engine/tests/try_photos.py a.jpg b.jpg c.jpg` - the REAL models on your own photos. Same person should score above 0.45, different people usually below 0.30. **Run this first** and adjust `MATCH_THRESHOLD` if your camera conditions need it.

## Privacy and security built in
* Passwords hashed; sign-in locks for 5 minutes after 5 wrong tries; 8-hour sessions.
* Face vectors encrypted in the database (`backend/storage/.face_key`). **Back this file up. Without it the vectors cannot be read.** Never commit `backend/storage/`.
* Raw face photos are not kept. Only one small profile photo and the ID card image are stored, and only the right roles can open them.
* Security sees only name, department, one photo and campus status. Faculty see PRN, roll no, department, attendance. HOD sees everything. Every sign-in, approval and edit is in the HOD's activity log.
* Students tick a consent box. The HOD can deactivate an account, and rejecting a registration deletes its face data.

## Before real use (checklist)
1. Change the three default passwords. 2. Set SMTP details so OTP codes go by e-mail and set `UIVP_SHOW_OTP=0`:
   `SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD` environment variables.
3. Run behind HTTPS (needed for the camera on phones). 4. Back up `database/campus.db` and `backend/storage/`.
5. Face data is sensitive personal data (India's DPDP Act): keep the consent text, limit who is HOD, and delete data when students leave.
6. Liveness stops photos and paused screens, not a determined attacker with a video or 3D mask.

## Known limits
* Face accuracy depends on light and camera. Class photos work best when faces are at least ~40 px wide (shoot from the front, 2-3 photos).
* The ID card image is stored for the HOD to check by eye; it is not read automatically.
* Built for one college and up to a few hundred students on one computer. For more, move SQLite to PostgreSQL and run behind a production server (gunicorn/waitress).
