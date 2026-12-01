# SMART ATTENDANCE SYSTEM

A complete, offline-first **Smart Face Attendance Management System** desktop application built with Python, **PySide6**, **OpenCV Contrib (Haar Cascade + LBPH)**, **SQLite3**, and **OpenPyXL**.

---

## Features

- **Admin & Teacher Authentication**: Role-based login with PBKDF2-HMAC-SHA256 password hashing.
- **Academic Workspace Isolation**: Filter and manage records strictly by **Department**, **Academic Year**, **Semester**, and **Section**.
- **Student Enrollment & Local Biometrics**: Captures 20–30 quality-checked grayscale face samples via webcam, saves them locally, and trains the OpenCV LBPH recognizer.
- **Live Face Recognition Attendance**: Threaded camera scanner with Haar Cascade detection, LBPH distance thresholding, multi-frame stabilization, class membership verification, and duplicate marking prevention.
- **Manual Review & Finalization**: Review automatic statuses, toggle Present/Absent with optional correction reasons, and finalize sessions atomically.
- **Manual Attendance Fallback**: Record manual attendance sessions with a mandatory reason if camera hardware is unavailable.
- **Attendance Register & Student Profiles**: View class-wide percentages, subject-wise breakdowns, and date-wise attendance history.
- **Defaulters Module (75% Rule)**: Automatically flags students below the configurable threshold, marks zero-class subjects as `Not Applicable`, and exports formatted `.xlsx` reports.
- **Reports & Excel Export**: Daily, Subject-wise, Student-wise, Section-wise, Monthly, and Defaulter reports.
- **Backup & Restore + Audit Logs**: One-click `.zip` backup/restore of `attendance.db`, `face_data/`, and `trained_models/`, plus complete audit logging.

---

## Installation

1. **Create and activate a virtual environment** (Python 3.11+ recommended):

```powershell
python -m venv .venv
.venv\Scripts\activate
```

2. **Install dependencies** (ensure only `opencv-contrib-python` is installed, not multiple OpenCV packages):

```powershell
pip install -r requirements.txt
```

3. **Verify OpenCV LBPH support**:

```powershell
python -c "import cv2; print(cv2.face.LBPHFaceRecognizer_create())"
```

---

## Running the Application

```powershell
python main.py
```

On first launch, the SQLite database (`data/attendance.db`) and local directories are initialized automatically.

### Default Login Credentials
- **Admin**: `admin` / `admin123`
- **Teacher**: `teacher` / `teacher123`

*(Create new accounts or update users under **Settings → User Management**.)*

---

## Usage Workflow

1. **Configure Subjects**: Go to **Subject Management** to create subjects (e.g., `CS301 - Data Structures`) and assign them to a Department, Academic Year, and Semester.
2. **Enroll Students & Capture Faces**: Go to **Enroll Student → Enroll New Student**, fill in student details, and click **CAPTURE FACE & ENROLL**. Look at the camera while 25 quality-checked face samples are captured and the LBPH model is trained.
3. **Take Attendance**: Go to **Take Attendance**, select the class and assigned subject, and click **START ATTENDANCE SESSION**. Stand in front of the camera to mark attendance automatically. Click **END ATTENDANCE SESSION** to review or finalize.
4. **Inspect Register & Defaulters**: Use **Attendance Register** to view class percentages and double-click any student for their full profile. Use **Defaulters** to filter students below 75% and export to Excel.
5. **Export Reports**: Use **Reports** to generate Daily, Subject-wise, Student-wise, Section-wise, Monthly, or Defaulter reports in `.xlsx` format.

---

## Local Biometric Storage & Backup

All data is stored locally under `data/`:

- `data/attendance.db` — SQLite relational database
- `data/face_data/student_<label>/` — Preprocessed 200×200 grayscale face samples
- `data/trained_models/lbph_model.yml` — Trained OpenCV LBPH model
- `data/backups/` — Full `.zip` backups
- `data/exports/` — Exported `.xlsx` reports

To back up or restore the entire system, open **Settings → Backup & Restore**.

---

## Running Automated Tests

```powershell
pytest -v
```
