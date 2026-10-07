# UIVP frontend (UI preview) - folder: student_sequrity_fronted

Open `index.html` in VS Code with the **Live Server** extension (right-click > Open with Live Server).
Live Server matters: browsers allow the camera on `localhost`, but often block it on plain `file://`.
Without a camera the pages still work in demo mode.

```
student_sequrity_fronted/
  index.html            list of every screen
  assets/css/style.css  shared look (white + blue)
  assets/js/common.js   demo data, top bar, bottom nav, camera helper
  auth/                 login, student registration
  student/              attendance, subject detail, profile, password
  security/             scan, today's scans
  faculty/              take attendance, students, issues
  hod/                  home, students, register, approvals, activity log
```
All data is fake and lives in `assets/js/common.js` (`DB`). The backend will replace it with real API calls.
