from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, send_from_directory
)
from database import create_tables, get_connection
from PIL import Image
from io import BytesIO
from pathlib import Path
from datetime import datetime
import sqlite3
import uuid
import cv2
import numpy as np

app = Flask(__name__)
app.secret_key = "bioattend_secret_key"

BASE_DIR = Path(__file__).resolve().parent
FINGERPRINT_FOLDER = BASE_DIR / "fingerprints"
PROCESSED_FOLDER = BASE_DIR / "processed"

FINGERPRINT_FOLDER.mkdir(exist_ok=True)
PROCESSED_FOLDER.mkdir(exist_ok=True)

app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

ALLOWED_FORMATS = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "BMP": ".bmp",
    "TIFF": ".tif"
}

create_tables()


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

@app.route("/")
def home():
    connection = get_connection()

    total_students = connection.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]

    present_today = connection.execute(
        """SELECT COUNT(*) FROM attendance
           WHERE attendance_date = date('now', 'localtime')
           AND status = 'Present'"""
    ).fetchone()[0]

    absent_today = max(0, total_students - present_today)

    recent_attendance = connection.execute(
        """
        SELECT
            s.student_id,
            s.name,
            a.attendance_date,
            a.attendance_time,
            a.status
        FROM attendance a
        LEFT JOIN students s
            ON s.student_id = a.student_id
        ORDER BY a.attendance_date DESC,
                 a.attendance_time DESC
        LIMIT 5
        """
    ).fetchall()

    connection.close()

    return render_template(
        "index.html",
        total_students=total_students,
        present_today=present_today,
        absent_today=absent_today,
        present_students=present_today,
        absent_students=absent_today,
        recent_attendance=recent_attendance
    )


# --------------------------------------------------
# STUDENT REGISTRATION
# --------------------------------------------------

@app.route("/students")
def students():
    connection = get_connection()

    student_list = connection.execute(
        "SELECT * FROM students ORDER BY id DESC"
    ).fetchall()

    connection.close()

    return render_template(
        "students.html",
        students=student_list
    )


@app.route("/students/add", methods=["POST"])
def add_student():
    student_id = request.form.get("student_id", "").strip()
    name = request.form.get("name", "").strip()
    department = request.form.get("department", "").strip()
    semester = request.form.get("semester", "").strip()

    if not all([student_id, name, department, semester]):
        flash("Please fill in all student details.", "error")
        return redirect(url_for("students"))

    connection = get_connection()

    try:
        connection.execute(
            """INSERT INTO students
               (student_id, name, department, semester)
               VALUES (?, ?, ?, ?)""",
            (student_id, name, department, semester)
        )

        connection.commit()
        flash("Student registered successfully!", "success")

    except sqlite3.IntegrityError:
        flash("This Student ID is already registered.", "error")

    finally:
        connection.close()

    return redirect(url_for("students"))


# --------------------------------------------------
# FINGERPRINT ENROLLMENT
# --------------------------------------------------

@app.route("/fingerprint-enrollment")
def fingerprint_enrollment():
    connection = get_connection()

    student_list = connection.execute(
        """SELECT student_id, name, department, semester,
                  fingerprint_path
           FROM students
           ORDER BY name"""
    ).fetchall()

    connection.close()

    return render_template(
        "fingerprint_enrollment.html",
        students=student_list
    )


@app.route("/fingerprint-enrollment/upload", methods=["POST"])
def upload_fingerprint():
    student_id = request.form.get("student_id", "").strip()
    fingerprint_file = request.files.get("fingerprint_image")

    if not student_id:
        flash("Please select a student.", "error")
        return redirect(url_for("fingerprint_enrollment"))

    if not fingerprint_file or not fingerprint_file.filename:
        flash("Please choose a fingerprint image.", "error")
        return redirect(url_for("fingerprint_enrollment"))

    image_data = fingerprint_file.read()

    if not image_data:
        flash("The selected file is empty.", "error")
        return redirect(url_for("fingerprint_enrollment"))

    try:
        image = Image.open(BytesIO(image_data))
        image.verify()
        image = Image.open(BytesIO(image_data))

        if image.format not in ALLOWED_FORMATS:
            raise ValueError("Unsupported image format")

        image_format = image.format

    except Exception:
        flash(
            "Invalid image. Upload JPG, PNG, BMP or TIFF.",
            "error"
        )
        return redirect(url_for("fingerprint_enrollment"))

    connection = get_connection()

    student = connection.execute(
        "SELECT * FROM students WHERE student_id = ?",
        (student_id,)
    ).fetchone()

    if student is None:
        connection.close()
        flash("Student not found.", "error")
        return redirect(url_for("fingerprint_enrollment"))

    filename = f"{uuid.uuid4().hex}{ALLOWED_FORMATS[image_format]}"
    image_path = FINGERPRINT_FOLDER / filename

    try:
        image_path.write_bytes(image_data)

        connection.execute(
            """UPDATE students
               SET fingerprint_path = ?
               WHERE student_id = ?""",
            (f"fingerprints/{filename}", student_id)
        )

        connection.commit()

        flash(
            f"Fingerprint enrolled successfully for {student['name']}!",
            "success"
        )

    except Exception:
        if image_path.exists():
            image_path.unlink()

        flash("Could not save fingerprint image.", "error")

    finally:
        connection.close()

    return redirect(url_for("fingerprint_enrollment"))


# --------------------------------------------------
# IMAGE FILE ROUTES
# --------------------------------------------------

@app.route("/fingerprints/<path:filename>")
def fingerprint_file(filename):
    return send_from_directory(FINGERPRINT_FOLDER, filename)


@app.route("/processed/<path:filename>")
def processed_file(filename):
    return send_from_directory(PROCESSED_FOLDER, filename)


# --------------------------------------------------
# FINGERPRINT IMAGE PROCESSING
# --------------------------------------------------

@app.route("/fingerprint-processing")
def fingerprint_processing():
    connection = get_connection()

    student_list = connection.execute(
        """
        SELECT student_id, name, department, semester,
               fingerprint_path
        FROM students
        WHERE fingerprint_path IS NOT NULL
          AND fingerprint_path != ''
        ORDER BY name
        """
    ).fetchall()

    connection.close()

    return render_template(
        "fingerprint_processing.html",
        students=student_list,
        result=None
    )


# --------------------------------------------------
# MINUTIAE DETECTION FUNCTION
# --------------------------------------------------

def detect_minutiae(skeleton):

    endings = []
    bifurcations = []

    height, width = skeleton.shape

    for y in range(1, height - 1):
        for x in range(1, width - 1):

            if skeleton[y, x] != 255:
                continue

            neighbors = [
                skeleton[y - 1, x],
                skeleton[y - 1, x + 1],
                skeleton[y, x + 1],
                skeleton[y + 1, x + 1],
                skeleton[y + 1, x],
                skeleton[y + 1, x - 1],
                skeleton[y, x - 1],
                skeleton[y - 1, x - 1]
            ]

            neighbor_count = sum(
                1 for value in neighbors if value == 255
            )

            if neighbor_count == 1:
                endings.append((x, y))

            elif neighbor_count == 3:
                bifurcations.append((x, y))

    return endings, bifurcations


# --------------------------------------------------
# PROCESS FINGERPRINT IMAGE
# --------------------------------------------------

@app.route("/fingerprint-processing/process", methods=["POST"])
def process_fingerprint():

    student_id = request.form.get("student_id", "").strip()

    if not student_id:
        flash("Please select a student.", "error")
        return redirect(url_for("fingerprint_processing"))

    connection = get_connection()

    student = connection.execute(
        """
        SELECT student_id, name, fingerprint_path
        FROM students
        WHERE student_id = ?
        """,
        (student_id,)
    ).fetchone()

    connection.close()

    if student is None:
        flash("Student not found.", "error")
        return redirect(url_for("fingerprint_processing"))

    if not student["fingerprint_path"]:
        flash("This student has no enrolled fingerprint image.", "error")
        return redirect(url_for("fingerprint_processing"))

    image_path = BASE_DIR / student["fingerprint_path"]

    if not image_path.exists():
        flash("Fingerprint image file was not found.", "error")
        return redirect(url_for("fingerprint_processing"))

    if not hasattr(cv2, "ximgproc") or not hasattr(
        cv2.ximgproc, "thinning"
    ):
        flash(
            "Fingerprint thinning is unavailable. "
            "Please check your OpenCV installation.",
            "error"
        )
        return redirect(url_for("fingerprint_processing"))

    original = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)

    if original is None:
        flash("Unable to read the fingerprint image.", "error")
        return redirect(url_for("fingerprint_processing"))

    height, width = original.shape
    maximum_dimension = 1200

    if max(height, width) > maximum_dimension:
        scale = maximum_dimension / max(height, width)

        new_width = int(width * scale)
        new_height = int(height * scale)

        original = cv2.resize(
            original,
            (new_width, new_height),
            interpolation=cv2.INTER_AREA
        )

    grayscale = original.copy()

    denoised = cv2.GaussianBlur(
        grayscale,
        (3, 3),
        0
    )

    clahe = cv2.createCLAHE(
        clipLimit=2.0,
        tileGridSize=(8, 8)
    )

    enhanced = clahe.apply(denoised)

    binary = cv2.adaptiveThreshold(
        enhanced,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        21,
        5
    )

    binary = cv2.bitwise_not(binary)

    skeleton = cv2.ximgproc.thinning(
        binary,
        thinningType=cv2.ximgproc.THINNING_ZHANGSUEN
    )

    endings, bifurcations = detect_minutiae(skeleton)

    minutiae_image = cv2.cvtColor(
        grayscale,
        cv2.COLOR_GRAY2BGR
    )

    for x, y in endings:
        cv2.circle(
            minutiae_image,
            (x, y),
            4,
            (0, 0, 255),
            -1
        )

    for x, y in bifurcations:
        cv2.circle(
            minutiae_image,
            (x, y),
            4,
            (0, 255, 0),
            -1
        )

    unique_id = uuid.uuid4().hex

    grayscale_name = f"{unique_id}_grayscale.png"
    enhanced_name = f"{unique_id}_enhanced.png"
    binary_name = f"{unique_id}_binary.png"
    thinned_name = f"{unique_id}_thinned.png"
    minutiae_name = f"{unique_id}_minutiae.png"

    cv2.imwrite(
        str(PROCESSED_FOLDER / grayscale_name),
        grayscale
    )

    cv2.imwrite(
        str(PROCESSED_FOLDER / enhanced_name),
        enhanced
    )

    cv2.imwrite(
        str(PROCESSED_FOLDER / binary_name),
        binary
    )

    cv2.imwrite(
        str(PROCESSED_FOLDER / thinned_name),
        skeleton
    )

    cv2.imwrite(
        str(PROCESSED_FOLDER / minutiae_name),
        minutiae_image
    )

    result = {
        "student_id": student["student_id"],
        "student_name": student["name"],
        "original": url_for(
            "fingerprint_file",
            filename=Path(student["fingerprint_path"]).name
        ),
        "grayscale": url_for(
            "processed_file",
            filename=grayscale_name
        ),
        "enhanced": url_for(
            "processed_file",
            filename=enhanced_name
        ),
        "binary": url_for(
            "processed_file",
            filename=binary_name
        ),
        "thinned": url_for(
            "processed_file",
            filename=thinned_name
        ),
        "minutiae": url_for(
            "processed_file",
            filename=minutiae_name
        ),
        "endings": len(endings),
        "bifurcations": len(bifurcations)
    }

    connection = get_connection()

    student_list = connection.execute(
        """
        SELECT student_id, name, department, semester,
               fingerprint_path
        FROM students
        WHERE fingerprint_path IS NOT NULL
          AND fingerprint_path != ''
        ORDER BY name
        """
    ).fetchall()

    connection.close()

    return render_template(
        "fingerprint_processing.html",
        students=student_list,
        result=result
    )


# --------------------------------------------------
# FINGERPRINT IDENTIFICATION
# --------------------------------------------------

def compare_fingerprints(query_image, enrolled_image):
    """
    Compare two fingerprint images using ORB descriptors and RANSAC.

    Similarity percentage = geometrically consistent (RANSAC inlier)
    feature matches / ratio-tested feature matches * 100.

    This is an experimental image-similarity score, not a probability
    that two samples belong to the same person.
    """

    def prepare_fingerprint(image):
        # Normalize contrast and reduce small image noise.
        if image is None or image.size == 0:
            return None

        if len(image.shape) == 3:
            image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        image = cv2.resize(
            image, (500, 600), interpolation=cv2.INTER_AREA
        )
        image = cv2.GaussianBlur(image, (3, 3), 0)

        clahe = cv2.createCLAHE(
            clipLimit=2.0,
            tileGridSize=(8, 8)
        )
        return clahe.apply(image)

    query_prepared = prepare_fingerprint(query_image)
    enrolled_prepared = prepare_fingerprint(enrolled_image)

    if query_prepared is None or enrolled_prepared is None:
        return 0, 0.0

    # More ORB features can help when part of a fingerprint is obscured.
    orb = cv2.ORB_create(
        nfeatures=4000,
        scaleFactor=1.2,
        nlevels=8,
        edgeThreshold=15,
        patchSize=31,
        fastThreshold=7
    )

    query_keypoints, query_descriptors = orb.detectAndCompute(
        query_prepared, None
    )
    enrolled_keypoints, enrolled_descriptors = orb.detectAndCompute(
        enrolled_prepared, None
    )

    if (
        query_descriptors is None
        or enrolled_descriptors is None
        or len(query_keypoints) < 8
        or len(enrolled_keypoints) < 8
    ):
        return 0, 0.0

    matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)

    try:
        matches = matcher.knnMatch(
            query_descriptors,
            enrolled_descriptors,
            k=2
        )
    except cv2.error:
        return 0, 0.0

    # Lowe ratio test removes ambiguous descriptor matches.
    good_matches = []
    for pair in matches:
        if len(pair) == 2:
            first, second = pair
            if first.distance < 0.78 * second.distance:
                good_matches.append(first)

    if len(good_matches) < 8:
        return 0, 0.0

    query_points = np.float32([
        query_keypoints[match.queryIdx].pt
        for match in good_matches
    ]).reshape(-1, 1, 2)

    enrolled_points = np.float32([
        enrolled_keypoints[match.trainIdx].pt
        for match in good_matches
    ]).reshape(-1, 1, 2)

    try:
        homography, mask = cv2.findHomography(
            query_points,
            enrolled_points,
            cv2.RANSAC,
            5.0
        )
    except cv2.error:
        return 0, 0.0

    if homography is None or mask is None:
        return 0, 0.0

    inliers = int(np.sum(mask))

    # Percentage of accepted feature matches that agree geometrically.
    # This gives a bounded 0-100 similarity score.
    similarity = (inliers / len(good_matches)) * 100.0

    return inliers, round(similarity, 2)


# --------------------------------------------------
# FINGERPRINT IDENTIFICATION PAGE
# --------------------------------------------------

@app.route("/fingerprint-identification")
def fingerprint_identification():

    return render_template(
        "fingerprint_identification.html",
        result=None
    )


# --------------------------------------------------
# IDENTIFY STUDENT USING FINGERPRINT IMAGE
# --------------------------------------------------

@app.route(
    "/fingerprint-identification/identify",
    methods=["POST"]
)
def identify_fingerprint():

    uploaded_file = request.files.get("fingerprint_image")

    if uploaded_file is None or uploaded_file.filename == "":
        flash("Please upload a fingerprint image.", "error")
        return redirect(url_for("fingerprint_identification"))

    try:
        image_bytes = uploaded_file.read()

        pil_image = Image.open(BytesIO(image_bytes))
        pil_image.verify()

        if pil_image.format not in ALLOWED_FORMATS:
            flash(
                "Please upload a JPG, PNG, BMP or TIFF image.",
                "error"
            )
            return redirect(url_for("fingerprint_identification"))

        query_image = cv2.imdecode(
            np.frombuffer(image_bytes, dtype=np.uint8),
            cv2.IMREAD_GRAYSCALE
        )

        if query_image is None:
            flash("Unable to read the uploaded image.", "error")
            return redirect(url_for("fingerprint_identification"))

        query_image = cv2.resize(
            query_image,
            (500, 600),
            interpolation=cv2.INTER_AREA
        )

    except Exception:
        flash(
            "Invalid fingerprint image. Please try another image.",
            "error"
        )
        return redirect(url_for("fingerprint_identification"))

    connection = get_connection()

    students = connection.execute(
        """
        SELECT id, student_id, name, department, semester,
               fingerprint_path
        FROM students
        WHERE fingerprint_path IS NOT NULL
          AND fingerprint_path != ''
        """
    ).fetchall()

    connection.close()

    candidates = []

    for student in students:

        enrolled_path = BASE_DIR / student["fingerprint_path"]

        if not enrolled_path.exists():
            continue

        enrolled_image = cv2.imread(
            str(enrolled_path),
            cv2.IMREAD_GRAYSCALE
        )

        if enrolled_image is None:
            continue

        enrolled_image = cv2.resize(
            enrolled_image,
            (500, 600),
            interpolation=cv2.INTER_AREA
        )

        inliers, score = compare_fingerprints(
            query_image,
            enrolled_image
        )

        candidates.append({
            "id": student["id"],
            "student_id": student["student_id"],
            "name": student["name"],
            "department": student["department"],
            "semester": student["semester"],
            "score": score,
            "inliers": inliers
        })

    if not candidates:

        result = {
            "matched": False,
            "message": (
                "No enrolled fingerprint images were available "
                "for comparison."
            )
        }

    else:

        candidates.sort(
            key=lambda item: item["score"],
            reverse=True
        )

        best_candidate = candidates[0]

        if (
            best_candidate["inliers"] >= 8
            and best_candidate["score"] >= 70
        ):

            result = {
                "matched": True,
                "student": best_candidate,
                "message": (
                    "Fingerprint similarity is 70% or higher. "
                    "Please verify the result manually."
                )
            }

        else:

            result = {
                "matched": False,
                "message": (
                    "Fingerprint similarity is below 70%, or there are not "
                    "enough consistent feature matches."
                ),
                "best_candidate": best_candidate
            }

    return render_template(
        "fingerprint_identification.html",
        result=result
    )


# --------------------------------------------------
# ATTENDANCE MANAGEMENT
# --------------------------------------------------

@app.route("/attendance")
def attendance():

    search_query = request.args.get("q", "").strip()
    selected_date = request.args.get("date", "").strip()

    connection = get_connection()

    total_students = connection.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]

    today = datetime.now().strftime("%Y-%m-%d")

    present_today = connection.execute(
        """
        SELECT COUNT(*)
        FROM attendance
        WHERE attendance_date = ?
          AND status = 'Present'
        """,
        (today,)
    ).fetchone()[0]

    query = """
        SELECT a.id, a.student_id, s.name,
               a.attendance_date, a.attendance_time, a.status
        FROM attendance a
        LEFT JOIN students s
            ON a.student_id = s.student_id
        WHERE 1=1
    """

    parameters = []

    if search_query:
        query += """
            AND (
                a.student_id LIKE ?
                OR s.name LIKE ?
            )
        """
        parameters.extend([
            f"%{search_query}%",
            f"%{search_query}%"
        ])

    if selected_date:
        query += " AND a.attendance_date = ?"
        parameters.append(selected_date)

    query += " ORDER BY a.id DESC"

    attendance_records = connection.execute(
        query,
        parameters
    ).fetchall()

    total_records = connection.execute(
        "SELECT COUNT(*) FROM attendance"
    ).fetchone()[0]

    connection.close()

    return render_template(
        "attendance.html",
        total_records=total_records,
        present_today=present_today,
        total_students=total_students,
        attendance_records=attendance_records,
        search_query=search_query,
        selected_date=selected_date,
        filtered_records=len(attendance_records)
    )


# --------------------------------------------------
# DOWNLOAD ATTENDANCE REPORT AS TEXT FILE
# --------------------------------------------------

@app.route("/attendance/export")
def export_attendance():

    connection = get_connection()

    records = connection.execute(
        """
        SELECT a.student_id, s.name,
               a.attendance_date, a.attendance_time, a.status
        FROM attendance a
        LEFT JOIN students s
            ON a.student_id = s.student_id
        ORDER BY a.attendance_date DESC, a.attendance_time DESC
        """
    ).fetchall()

    connection.close()

    lines = []

    lines.append("=" * 85)
    lines.append("                 BIOATTEND - ATTENDANCE REPORT")
    lines.append("=" * 85)
    lines.append("")

    header = (
        f"{'Sl.No':<7}"
        f"{'Student ID':<15}"
        f"{'Student Name':<22}"
        f"{'Date':<14}"
        f"{'Time':<12}"
        f"{'Status':<12}"
    )

    lines.append(header)
    lines.append("-" * 85)

    for index, record in enumerate(records, start=1):

        student_name = record["name"] or "Unknown"

        line = (
            f"{index:<7}"
            f"{record['student_id']:<15}"
            f"{student_name[:20]:<22}"
            f"{record['attendance_date']:<14}"
            f"{record['attendance_time']:<12}"
            f"{record['status']:<12}"
        )

        lines.append(line)

    lines.append("-" * 85)
    lines.append("")
    lines.append(f"Total Attendance Records: {len(records)}")
    lines.append("")
    lines.append("Generated by BIOATTEND System")

    report_text = "\n".join(lines)

    response = app.response_class(
        response=report_text,
        status=200,
        mimetype="text/plain"
    )

    response.headers["Content-Disposition"] = (
        "attachment; filename=BIOATTEND_Attendance_Report.txt"
    )

    return response


# --------------------------------------------------
# CONFIRM STUDENT ATTENDANCE
# --------------------------------------------------

@app.route("/attendance/confirm", methods=["POST"])
def confirm_attendance():

    student_id = request.form.get("student_id", "").strip()

    if not student_id:
        flash("Student ID is missing.", "error")
        return redirect(url_for("attendance"))

    connection = get_connection()

    student = connection.execute(
        """
        SELECT student_id, name
        FROM students
        WHERE student_id = ?
        """,
        (student_id,)
    ).fetchone()

    if student is None:
        connection.close()
        flash("Student not found.", "error")
        return redirect(url_for("attendance"))

    now = datetime.now()

    attendance_date = now.strftime("%Y-%m-%d")
    attendance_time = now.strftime("%H:%M:%S")

    try:

        cursor = connection.execute(
            """
            INSERT OR IGNORE INTO attendance
            (student_id, attendance_date, attendance_time, status)
            VALUES (?, ?, ?, 'Present')
            """,
            (
                student_id,
                attendance_date,
                attendance_time
            )
        )

        connection.commit()

        if cursor.rowcount == 1:
            flash(
                f"Attendance marked successfully for {student['name']}.",
                "success"
            )
        else:
            flash(
                f"Attendance is already marked today for {student['name']}.",
                "warning"
            )

    except sqlite3.Error as error:

        flash(
            f"Unable to save attendance: {error}",
            "error"
        )

    finally:
        connection.close()

    return redirect(url_for("attendance"))


# --------------------------------------------------
# STUDENT-WISE ATTENDANCE SUMMARY
# --------------------------------------------------

@app.route("/attendance-summary")
def attendance_summary():

    search_query = request.args.get("q", "").strip()

    connection = get_connection()

    query = """
        SELECT
            s.student_id,
            s.name,
            s.department,
            s.semester,
            COUNT(
                CASE
                    WHEN a.status = 'Present' THEN 1
                END
            ) AS present_days
        FROM students s
        LEFT JOIN attendance a
            ON s.student_id = a.student_id
    """

    parameters = []

    if search_query:
        query += """
            WHERE s.student_id LIKE ?
               OR s.name LIKE ?
        """

        search_value = f"%{search_query}%"
        parameters = [search_value, search_value]

    query += """
        GROUP BY
            s.student_id,
            s.name,
            s.department,
            s.semester
        ORDER BY s.name
    """

    summary_records = connection.execute(
        query,
        parameters
    ).fetchall()

    connection.close()

    return render_template(
        "attendance_summary.html",
        summary_records=summary_records,
        search_query=search_query
    )


# --------------------------------------------------
# DOWNLOAD STUDENT-WISE SUMMARY AS TEXT FILE
# --------------------------------------------------

@app.route("/attendance-summary/export")
def export_attendance_summary():

    search_query = request.args.get("q", "").strip()

    connection = get_connection()

    query = """
        SELECT
            s.student_id,
            s.name,
            s.department,
            s.semester,
            COUNT(
                CASE
                    WHEN a.status = 'Present' THEN 1
                END
            ) AS total_present
        FROM students s
        LEFT JOIN attendance a
            ON s.student_id = a.student_id
    """

    parameters = []

    if search_query:
        query += """
            WHERE s.student_id LIKE ?
               OR s.name LIKE ?
        """

        search_value = f"%{search_query}%"
        parameters = [search_value, search_value]

    query += """
        GROUP BY
            s.student_id,
            s.name,
            s.department,
            s.semester
        ORDER BY s.name
    """

    summary_records = connection.execute(
        query,
        parameters
    ).fetchall()

    connection.close()

    lines = []

    lines.append("=" * 100)
    lines.append("             BIOATTEND - STUDENT-WISE ATTENDANCE SUMMARY")
    lines.append("=" * 100)
    lines.append("")

    header = (
        f"{'Sl.No':<7}"
        f"{'Student ID':<15}"
        f"{'Student Name':<25}"
        f"{'Department':<20}"
        f"{'Semester':<12}"
        f"{'Present Days':<15}"
    )

    lines.append(header)
    lines.append("-" * 100)

    for index, record in enumerate(summary_records, start=1):

        line = (
            f"{index:<7}"
            f"{record['student_id']:<15}"
            f"{record['name'][:23]:<25}"
            f"{record['department'][:18]:<20}"
            f"{record['semester']:<12}"
            f"{record['total_present']:<15}"
        )

        lines.append(line)

    lines.append("-" * 100)
    lines.append("")
    lines.append(f"Total Students: {len(summary_records)}")
    lines.append("")
    lines.append("Generated by BIOATTEND System")

    report_text = "\n".join(lines)

    response = app.response_class(
        response=report_text,
        status=200,
        mimetype="text/plain"
    )

    response.headers["Content-Disposition"] = (
        "attachment; filename=BIOATTEND_Student_Attendance_Summary.txt"
    )

    return response


# --------------------------------------------------
# FILE SIZE ERROR HANDLER
# --------------------------------------------------

@app.errorhandler(413)
def file_too_large(error):

    flash(
        "The uploaded file is too large. Maximum allowed size is 5 MB.",
        "error"
    )

    return redirect(url_for("fingerprint_enrollment"))


# --------------------------------------------------
# RUN BIOATTEND APPLICATION
# --------------------------------------------------


# --------------------------------------------------
# COURSE-WISE STUDENT VIEW
# --------------------------------------------------

@app.route("/course-wise")
def course_wise():
    selected_course = request.args.get("course", "").strip()
    connection = get_connection()

    courses = connection.execute(
        """SELECT DISTINCT department
           FROM students
           WHERE department IS NOT NULL AND TRIM(department) != ''
           ORDER BY department"""
    ).fetchall()

    if selected_course:
        student_list = connection.execute(
            """SELECT student_id, name, department, semester, fingerprint_path
               FROM students
               WHERE department = ?
               ORDER BY name""",
            (selected_course,)
        ).fetchall()
    else:
        student_list = connection.execute(
            """SELECT student_id, name, department, semester, fingerprint_path
               FROM students
               ORDER BY department, name"""
        ).fetchall()

    connection.close()

    return render_template(
        "course_wise.html",
        courses=courses,
        students=student_list,
        selected_course=selected_course
    )


if __name__ == "__main__":
    app.run(debug=True)