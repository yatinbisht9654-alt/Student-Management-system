import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

import streamlit as st
from PIL import Image


APP_TITLE = "Student Management System"
DB_PATH = Path(__file__).with_name("students.db")
UPLOADS_DIR = Path(__file__).with_name("uploads")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                student_id TEXT PRIMARY KEY,
                student_name TEXT NOT NULL,
                class_name TEXT NOT NULL,
                course TEXT NOT NULL,
                age INTEGER NOT NULL,
                photo_path TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_students_name ON students(student_name)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_students_class ON students(class_name)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_students_course ON students(course)")


def ensure_uploads_dir() -> None:
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def save_uploaded_photo(student_id: str, uploaded_file) -> Optional[str]:
    if uploaded_file is None:
        return None

    ensure_uploads_dir()
    ext = Path(uploaded_file.name).suffix.lower().strip(".")
    if ext not in {"png", "jpg", "jpeg", "webp"}:
        raise ValueError("Unsupported image type. Please upload PNG/JPG/JPEG/WEBP.")

    safe_id = "".join(ch for ch in student_id if ch.isalnum() or ch in {"-", "_"}).strip()
    if not safe_id:
        safe_id = "student"

    out_path = UPLOADS_DIR / f"{safe_id}.{ext}"
    image = Image.open(uploaded_file)
    image = image.convert("RGB") if ext in {"jpg", "jpeg"} else image
    image.save(out_path)
    return str(out_path)


def upsert_student(
    student_id: str,
    student_name: str,
    class_name: str,
    course: str,
    age: int,
    photo_path: Optional[str],
) -> None:
    created_at = datetime.now().isoformat(timespec="seconds")
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT photo_path FROM students WHERE student_id = ?",
            (student_id,),
        ).fetchone()
        existing_photo = existing["photo_path"] if existing else None

        final_photo = photo_path if photo_path is not None else existing_photo
        conn.execute(
            """
            INSERT INTO students(student_id, student_name, class_name, course, age, photo_path, created_at)
            VALUES(?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id) DO UPDATE SET
                student_name = excluded.student_name,
                class_name   = excluded.class_name,
                course       = excluded.course,
                age          = excluded.age,
                photo_path   = excluded.photo_path
            """,
            (student_id, student_name, class_name, course, age, final_photo, created_at),
        )


def delete_student(student_id: str) -> None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT photo_path FROM students WHERE student_id = ?",
            (student_id,),
        ).fetchone()
        if row and row["photo_path"]:
            try:
                Path(row["photo_path"]).unlink(missing_ok=True)
            except Exception:
                pass
        conn.execute("DELETE FROM students WHERE student_id = ?", (student_id,))


def fetch_students(
    q: str = "",
    class_filter: str = "All",
    course_filter: str = "All",
) -> list[sqlite3.Row]:
    where = []
    params: list[object] = []

    if q.strip():
        where.append("(student_id LIKE ? OR student_name LIKE ?)")
        like = f"%{q.strip()}%"
        params.extend([like, like])

    if class_filter != "All":
        where.append("class_name = ?")
        params.append(class_filter)

    if course_filter != "All":
        where.append("course = ?")
        params.append(course_filter)

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    with get_conn() as conn:
        return conn.execute(
            f"SELECT * FROM students {where_sql} ORDER BY created_at DESC",
            params,
        ).fetchall()


def fetch_distinct(field: str) -> list[str]:
    if field not in {"class_name", "course"}:
        return []
    with get_conn() as conn:
        rows = conn.execute(f"SELECT DISTINCT {field} AS v FROM students ORDER BY v").fetchall()
    return [r["v"] for r in rows if r["v"]]


def get_student(student_id: str) -> Optional[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute("SELECT * FROM students WHERE student_id = ?", (student_id,)).fetchone()


def inject_css() -> None:
    st.markdown(
        """
        <style>
          :root {
            --bg0: #070A12;
            --bg1: rgba(255,255,255,0.06);
            --bg2: rgba(255,255,255,0.10);
            --bd: rgba(255,255,255,0.12);
            --tx: rgba(255,255,255,0.92);
            --muted: rgba(255,255,255,0.70);
            --acc: #7C3AED;
            --acc2: #22D3EE;
          }
          .stApp {
            background:
              radial-gradient(1200px 600px at 10% 0%, rgba(124,58,237,0.30), transparent 55%),
              radial-gradient(900px 550px at 95% 10%, rgba(34,211,238,0.25), transparent 45%),
              linear-gradient(180deg, var(--bg0), #0B1020 50%, #070A12);
            color: var(--tx);
          }
          [data-testid="stSidebar"] {
            background: linear-gradient(180deg, rgba(255,255,255,0.06), rgba(255,255,255,0.03));
            border-right: 1px solid var(--bd);
          }
          .block-container { padding-top: 1.2rem; padding-bottom: 3rem; }
          .sms-hero {
            padding: 18px 18px;
            border: 1px solid var(--bd);
            border-radius: 18px;
            background: linear-gradient(135deg, rgba(124,58,237,0.20), rgba(34,211,238,0.10));
          }
          .sms-hero h1 { margin: 0; font-size: 1.55rem; letter-spacing: .2px; }
          .sms-hero p { margin: 8px 0 0; color: var(--muted); }
          .sms-card {
            border: 1px solid var(--bd);
            border-radius: 18px;
            padding: 14px 14px;
            background: rgba(255,255,255,0.06);
            box-shadow: 0 18px 40px rgba(0,0,0,0.18);
          }
          .sms-kpi {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 10px;
            margin-top: 12px;
          }
          .sms-kpi .k {
            border: 1px solid var(--bd);
            border-radius: 16px;
            padding: 10px 12px;
            background: rgba(255,255,255,0.06);
          }
          .sms-kpi .k .v { font-size: 1.2rem; font-weight: 700; }
          .sms-kpi .k .l { font-size: .82rem; color: var(--muted); margin-top: 2px; }
          @media (max-width: 900px) {
            .sms-kpi { grid-template-columns: repeat(2, minmax(0, 1fr)); }
          }
          @media (max-width: 520px) {
            .sms-kpi { grid-template-columns: 1fr; }
          }
        </style>
        """,
        unsafe_allow_html=True,
    )


def kpis(rows: list[sqlite3.Row]) -> Tuple[int, int, int, float]:
    total = len(rows)
    classes = len({r["class_name"] for r in rows})
    courses = len({r["course"] for r in rows})
    avg_age = round(sum(int(r["age"]) for r in rows) / total, 1) if total else 0.0
    return total, classes, courses, avg_age


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, page_icon="🎓", layout="wide")
    inject_css()
    init_db()
    ensure_uploads_dir()

    st.markdown(
        """
        <div class="sms-hero">
          <h1>🎓 Student Management System</h1>
          <p>Add students, upload photos, and manage records in a clean dashboard.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.markdown("### Navigation")
        mode = st.radio(
            "Choose a section",
            ["Dashboard", "Add / Update Student", "Delete Student"],
            label_visibility="collapsed",
        )
        st.markdown("---")
        st.caption("Data is stored locally in `students.db`.")

    all_rows = fetch_students()
    total, classes, courses, avg_age = kpis(all_rows)

    st.markdown(
        f"""
        <div class="sms-kpi">
          <div class="k"><div class="v">{total}</div><div class="l">Total Students</div></div>
          <div class="k"><div class="v">{classes}</div><div class="l">Classes</div></div>
          <div class="k"><div class="v">{courses}</div><div class="l">Courses</div></div>
          <div class="k"><div class="v">{avg_age}</div><div class="l">Avg Age</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")

    if mode == "Dashboard":
        left, right = st.columns([1.2, 0.8], gap="large")
        with left:
            st.markdown("### Students")
            q = st.text_input("Search by ID or Name", placeholder="e.g. 101 or Rahul", label_visibility="visible")
            class_opts = ["All"] + fetch_distinct("class_name")
            course_opts = ["All"] + fetch_distinct("course")
            c1, c2 = st.columns(2)
            with c1:
                class_filter = st.selectbox("Filter by Class", class_opts)
            with c2:
                course_filter = st.selectbox("Filter by Course", course_opts)

            rows = fetch_students(q=q, class_filter=class_filter, course_filter=course_filter)
            if not rows:
                st.info("No students found. Use **Add / Update Student** to create your first record.")
            else:
                table = [
                    {
                        "Student ID": r["student_id"],
                        "Name": r["student_name"],
                        "Class": r["class_name"],
                        "Course": r["course"],
                        "Age": int(r["age"]),
                        "Created": r["created_at"],
                    }
                    for r in rows
                ]
                st.dataframe(table, use_container_width=True, hide_index=True)

        with right:
            st.markdown("### Profile Preview")
            pick_id = st.selectbox(
                "Select student to preview",
                options=[""] + [r["student_id"] for r in all_rows],
                format_func=lambda x: "Choose a student..." if x == "" else x,
            )
            if pick_id:
                r = get_student(pick_id)
                if r is None:
                    st.warning("Student not found.")
                else:
                    st.markdown('<div class="sms-card">', unsafe_allow_html=True)
                    cA, cB = st.columns([0.52, 0.48])
                    with cA:
                        if r["photo_path"] and Path(r["photo_path"]).exists():
                            st.image(r["photo_path"], use_container_width=True)
                        else:
                            st.info("No photo uploaded.")
                    with cB:
                        st.markdown(f"**ID:** {r['student_id']}")
                        st.markdown(f"**Name:** {r['student_name']}")
                        st.markdown(f"**Class:** {r['class_name']}")
                        st.markdown(f"**Course:** {r['course']}")
                        st.markdown(f"**Age:** {int(r['age'])}")
                        st.caption(f"Created: {r['created_at']}")
                    st.markdown("</div>", unsafe_allow_html=True)

    elif mode == "Add / Update Student":
        st.markdown("### Add / Update Student")

        with st.expander("Tip: Updating an existing Student ID will overwrite details", expanded=True):
            st.write("Upload is optional. If you don’t upload a new photo while updating, the previous photo stays.")

        c1, c2 = st.columns([1, 1], gap="large")
        with c1:
            with st.form("student_form", clear_on_submit=False):
                student_id = st.text_input("Student ID", placeholder="e.g. STU-001")
                student_name = st.text_input("Student Name", placeholder="e.g. Aditi Sharma")
                class_name = st.text_input("Class", placeholder="e.g. 10-A")
                course = st.text_input("Course", placeholder="e.g. Science")
                age = st.number_input("Age", min_value=1, max_value=120, value=18, step=1)
                photo = st.file_uploader("Upload Photo (from gallery)", type=["png", "jpg", "jpeg", "webp"])
                submitted = st.form_submit_button("Save Student")

            if submitted:
                try:
                    sid = student_id.strip()
                    if not sid:
                        raise ValueError("Student ID is required.")
                    if not student_name.strip():
                        raise ValueError("Student Name is required.")
                    if not class_name.strip():
                        raise ValueError("Class is required.")
                    if not course.strip():
                        raise ValueError("Course is required.")

                    new_photo_path = save_uploaded_photo(sid, photo) if photo else None
                    upsert_student(
                        student_id=sid,
                        student_name=student_name.strip(),
                        class_name=class_name.strip(),
                        course=course.strip(),
                        age=int(age),
                        photo_path=new_photo_path,
                    )
                    st.success("Saved successfully.")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))

        with c2:
            st.markdown("### Quick Load (edit existing)")
            existing_ids = [r["student_id"] for r in all_rows]
            pick = st.selectbox(
                "Select Student ID",
                options=[""] + existing_ids,
                format_func=lambda x: "Select a student..." if x == "" else x,
            )
            if pick:
                r = get_student(pick)
                if r:
                    st.markdown('<div class="sms-card">', unsafe_allow_html=True)
                    st.markdown(f"**ID:** {r['student_id']}")
                    st.markdown(f"**Name:** {r['student_name']}")
                    st.markdown(f"**Class:** {r['class_name']}")
                    st.markdown(f"**Course:** {r['course']}")
                    st.markdown(f"**Age:** {int(r['age'])}")
                    if r["photo_path"] and Path(r["photo_path"]).exists():
                        st.image(r["photo_path"], use_container_width=True)
                    st.markdown("</div>", unsafe_allow_html=True)

    elif mode == "Delete Student":
        st.markdown("### Delete Student")
        if not all_rows:
            st.info("No students to delete.")
        else:
            pick = st.selectbox("Choose Student ID to delete", [r["student_id"] for r in all_rows])
            r = get_student(pick)
            if r:
                st.warning(f"You are about to delete **{r['student_name']}** (ID: **{r['student_id']}**).")
                confirm = st.checkbox("I understand this cannot be undone.")
                if st.button("Delete", disabled=not confirm, type="primary"):
                    delete_student(pick)
                    st.success("Deleted.")
                    st.rerun()


if __name__ == "__main__":
    main()

