# Railway Face Scanner Update

## Purpose
Update the hands-free face scanner on the existing VIT Pune Student Security System without replacing OTP authentication, saved student/faculty records, or the database.

## Files to update
Replace only these files in the existing repository:

- `face_engine/config.py`
- `face_engine/engine.py`
- `face_engine/detector.py`
- `backend/routes/security_gate.py`
- `frontend/security/scan.html`

## Deployment instructions
1. Back up the existing GitHub repository.
2. Replace only the five listed files with the updated versions.
3. Verify that no OTP, authentication, database, or unrelated files were changed.
4. Commit the changes to the same branch connected to Railway.
5. Wait for Railway to finish deploying.
6. Test OTP login, then test face scanning for entry and exit.

## Important
Keep the existing Railway start command and environment variables unchanged if the current deployment works. Test the live website after deployment. Do not upload or replace the database.

Passive face recognition does not provide the same anti-spoofing protection as a strict liveness challenge.
