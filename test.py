"""
LMS Backend Automated API Test Suite
Base URL: https://lms-backend-5r6q.onrender.com

Run:
    pip install requests pytest
    pytest lms_api_tests.py -v
    or
    python lms_api_tests.py   (standalone runner at bottom)
"""

import requests
import json
import time

BASE_URL = "https://lms-backend-5r6q.onrender.com"

# ─── Shared state (populated during test run) ───────────────────────────────
state = {
    "admin_token": None,
    "instructor_token": None,
    "student_token": None,
    "course_id": None,
    "classroom_id": None,
    "session_id": None,
    "assignment_id": None,
    "module_id": None,
    "chapter_id": None,
    "test_id": None,
    "test_submission_id": None,
    "assignment_submission_id": None,
    "dm_conversation_id": None,
    "group_id": None,
    "notification_id": None,
    "qa_post_id": None,
    "chat_post_id": None,
    "instructor_user_id": None,
    "student_user_id": None,
}

# ─── Test accounts (change these to match your DB or let registration create them) ──
ADMIN = {
    "email": "admin@lmstest.com",
    "password": "Admin@1234",
    "name": "Admin User",
    "role": "admin",
}
INSTRUCTOR = {
    "email": "instructor@lmstest.com",
    "password": "Instructor@1234",
    "full_name": "Test Instructor",
    "phone_number": "9876543210",
}
STUDENT = {
    "email": "student@lmstest.com",
    "password": "Student@1234",
    "full_name": "Test Student",
    "phone_number": "9876543211",
}


# ─── Helpers ────────────────────────────────────────────────────────────────
def auth_header(role="instructor"):
    token = state.get(f"{role}_token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def post(path, json_data=None, data=None, files=None, headers=None):
    h = headers or {}
    return requests.post(f"{BASE_URL}{path}", json=json_data, data=data, files=files, headers=h, timeout=30)


def get(path, params=None, headers=None):
    return requests.get(f"{BASE_URL}{path}", params=params, headers=headers or {}, timeout=30)


def put(path, json_data=None, data=None, headers=None):
    return requests.put(f"{BASE_URL}{path}", json=json_data, data=data, headers=headers or {}, timeout=30)


def patch(path, json_data=None, headers=None):
    return requests.patch(f"{BASE_URL}{path}", json=json_data, headers=headers or {}, timeout=30)


def delete(path, headers=None):
    return requests.delete(f"{BASE_URL}{path}", headers=headers or {}, timeout=30)


def ok(r, label):
    passed = r.status_code in (200, 201)
    status = "✅ PASS" if passed else f"❌ FAIL [{r.status_code}]"
    print(f"  {status}  {label}")
    if not passed:
        try:
            print(f"         {r.json()}")
        except Exception:
            print(f"         {r.text[:200]}")
    return passed


# ════════════════════════════════════════════════════════════════════════════
# 1. AUTH
# ════════════════════════════════════════════════════════════════════════════
def test_auth():
    print("\n── AUTH ──────────────────────────────────────────────")

    # Register admin (generic)
    r = post("/auth/register", json_data={
        "name": ADMIN["name"], "email": ADMIN["email"],
        "password": ADMIN["password"], "role": ADMIN["role"]
    })
    ok(r, "POST /auth/register (admin)")

    # Register instructor
    r = post("/auth/register/instructor", json_data={
        "full_name": INSTRUCTOR["full_name"],
        "email": INSTRUCTOR["email"],
        "phone_number": INSTRUCTOR["phone_number"],
        "password": INSTRUCTOR["password"],
        "specialization": "Python & ML",
        "experience_years": 3,
        "skills": ["Python", "Machine Learning", "SQL"],
    })
    ok(r, "POST /auth/register/instructor")

    # Register student
    r = post("/auth/register/student", json_data={
        "full_name": STUDENT["full_name"],
        "email": STUDENT["email"],
        "phone_number": STUDENT["phone_number"],
        "password": STUDENT["password"],
        "gender": "Male",
        "date_of_birth": "2003-01-15",
        "interests": ["AI", "Python"],
    })
    ok(r, "POST /auth/register/student")

    # Login admin
    r = post("/auth/login", json_data={"email": ADMIN["email"], "password": ADMIN["password"]})
    if ok(r, "POST /auth/login (admin)"):
        body = r.json()
        state["admin_token"] = body.get("access_token") or body.get("token")

    # Login instructor
    r = post("/auth/login", json_data={"email": INSTRUCTOR["email"], "password": INSTRUCTOR["password"]})
    if ok(r, "POST /auth/login (instructor)"):
        body = r.json()
        state["instructor_token"] = body.get("access_token") or body.get("token")

    # Login student
    r = post("/auth/login", json_data={"email": STUDENT["email"], "password": STUDENT["password"]})
    if ok(r, "POST /auth/login (student)"):
        body = r.json()
        state["student_token"] = body.get("access_token") or body.get("token")
        state["student_user_id"] = body.get("user_id") or body.get("id")


# ════════════════════════════════════════════════════════════════════════════
# 2. COURSES
# ════════════════════════════════════════════════════════════════════════════
def test_courses():
    print("\n── COURSES ───────────────────────────────────────────")
    h = auth_header("instructor")

    r = post("/courses/create", json_data={
        "course_code": "PY101",
        "name": "Python Fundamentals",
        "description": "Beginner Python course",
        "duration_months": 3,
        "total_lessons": 30,
    }, headers=h)
    if ok(r, "POST /courses/create"):
        state["course_id"] = r.json().get("id")

    r = get("/courses/", headers=h)
    ok(r, "GET /courses/")

    r = get("/courses/my", headers=h)
    ok(r, "GET /courses/my")

    if state["course_id"]:
        cid = state["course_id"]
        r = get(f"/courses/{cid}/batches")
        ok(r, f"GET /courses/{cid}/batches")

        r = put(f"/courses/update/{cid}", json_data={"description": "Updated description"}, headers=h)
        ok(r, f"PUT /courses/update/{cid}")

        r = get(f"/courses/{cid}/full-overview", headers=h)
        ok(r, f"GET /courses/{cid}/full-overview")


# ════════════════════════════════════════════════════════════════════════════
# 3. CLASSROOMS
# ════════════════════════════════════════════════════════════════════════════
def test_classrooms():
    print("\n── CLASSROOMS ────────────────────────────────────────")
    h = auth_header("instructor")
    cid = state["course_id"]
    if not cid:
        print("  ⚠️  Skipped — no course_id")
        return

    r = post("/classrooms/", json_data={
        "course_id": cid,
        "batch_name": "Batch-A",
        "room_name": "Room 101",
        "schedule_type": "weekday",
        "start_month": "2026-07",
        "class_days": "Mon,Wed,Fri",
        "start_time": "10:00",
        "end_time": "12:00",
    }, headers=h)
    if ok(r, "POST /classrooms/"):
        state["classroom_id"] = r.json().get("id")

    r = get("/classrooms/", headers=h)
    ok(r, "GET /classrooms/")

    if state["classroom_id"]:
        rid = state["classroom_id"]
        r = get(f"/classrooms/{rid}", headers=h)
        ok(r, f"GET /classrooms/{rid}")

        r = get(f"/classrooms/{rid}/schedule", headers=h)
        ok(r, f"GET /classrooms/{rid}/schedule")

        r = get(f"/classrooms/course/{cid}", headers=h)
        ok(r, f"GET /classrooms/course/{cid}")

        r = get(f"/classrooms/course/{cid}/full", headers=h)
        ok(r, f"GET /classrooms/course/{cid}/full")

        r = put(f"/classrooms/{rid}", json_data={"room_name": "Room 202"}, headers=h)
        ok(r, f"PUT /classrooms/{rid}")

        r = get(f"/courses/{cid}/classrooms", headers=h)
        ok(r, f"GET /courses/{cid}/classrooms")


# ════════════════════════════════════════════════════════════════════════════
# 4. ENROLLMENT
# ════════════════════════════════════════════════════════════════════════════
def test_enrollment():
    print("\n── ENROLLMENT ────────────────────────────────────────")
    h = auth_header("instructor")
    cid = state["course_id"]
    if not cid:
        print("  ⚠️  Skipped — no course_id")
        return

    r = get("/enroll/courses", headers=h)
    ok(r, "GET /enroll/courses")

    r = get("/enroll/batches", params={"course_id": cid}, headers=h)
    ok(r, "GET /enroll/batches")

    r = get("/enroll/generate-id", params={"course_id": cid}, headers=h)
    ok(r, "GET /enroll/generate-id")

    r = post("/enroll/student", params={
        "course_id": cid,
        "batch_name": "Batch-A",
        "first_name": "Auto",
        "last_name": "Student",
        "email": STUDENT["email"],
    }, headers=h)
    ok(r, "POST /enroll/student")

    # Instructor enrollment
    r = get("/instructor-enroll/courses", headers=h)
    ok(r, "GET /instructor-enroll/courses")

    r = get("/instructor-enroll/generate-id", headers=h)
    ok(r, "GET /instructor-enroll/generate-id")

    r = get("/instructor-enroll/list", headers=h)
    if ok(r, "GET /instructor-enroll/list"):
        data = r.json()
        if data:
            state["instructor_user_id"] = data[0].get("user_id") or data[0].get("id")


# ════════════════════════════════════════════════════════════════════════════
# 5. SESSIONS
# ════════════════════════════════════════════════════════════════════════════
def test_sessions():
    print("\n── SESSIONS ──────────────────────────────────────────")
    h = auth_header("instructor")
    rid = state["classroom_id"]
    if not rid:
        print("  ⚠️  Skipped — no classroom_id")
        return

    r = post("/sessions/start", params={"classroom_id": rid}, headers=h)
    if ok(r, "POST /sessions/start"):
        state["session_id"] = r.json().get("session_id") or r.json().get("id")

    r = get("/sessions/active", params={"classroom_id": rid}, headers=h)
    ok(r, "GET /sessions/active")

    # Student joins
    sh = auth_header("student")
    r = post("/sessions/join", params={"classroom_id": rid}, headers=sh)
    ok(r, "POST /sessions/join (student)")

    r = get("/sessions/history", headers=h)
    ok(r, "GET /sessions/history")

    if state["session_id"]:
        sid = state["session_id"]
        r = get(f"/sessions/session/{sid}")
        ok(r, f"GET /sessions/session/{sid}")

        r = post(f"/sessions/{sid}/access", headers=sh)
        ok(r, f"POST /sessions/{sid}/access")

        # Student leaves
        r = post("/sessions/leave", params={"session_id": sid}, headers=sh)
        ok(r, "POST /sessions/leave (student)")

        # Instructor ends
        r = post("/sessions/end", params={"session_id": sid}, headers=h)
        ok(r, "POST /sessions/end")


# ════════════════════════════════════════════════════════════════════════════
# 6. ATTENDANCE
# ════════════════════════════════════════════════════════════════════════════
def test_attendance():
    print("\n── ATTENDANCE ────────────────────────────────────────")
    sh = auth_header("student")
    sid = state["session_id"]
    if not sid:
        print("  ⚠️  Skipped — no session_id")
        return

    r = post("/attendance/join", params={"session_id": sid}, headers=sh)
    ok(r, "POST /attendance/join")

    r = get(f"/attendance/session/{sid}", headers=sh)
    ok(r, f"GET /attendance/session/{sid}")

    r = post("/attendance/leave", params={"session_id": sid}, headers=sh)
    ok(r, "POST /attendance/leave")

    # Student attendance summary
    r = get("/students/me/attendance/summary", headers=sh)
    ok(r, "GET /students/me/attendance/summary")

    r = get("/students/me/attendance/history", headers=sh)
    ok(r, "GET /students/me/attendance/history")

    r = get("/students/me/attendance/details", headers=sh)
    ok(r, "GET /students/me/attendance/details")


# ════════════════════════════════════════════════════════════════════════════
# 7. MODULES & CHAPTERS
# ════════════════════════════════════════════════════════════════════════════
def test_modules():
    print("\n── MODULES & CHAPTERS ────────────────────────────────")
    h = auth_header("instructor")
    cid = state["course_id"]
    if not cid:
        print("  ⚠️  Skipped — no course_id")
        return

    r = post("/modules/", json_data={
        "title": "Module 1: Python Basics",
        "order": 1,
        "course_id": cid,
        "batch_name": "Batch-A",
    }, headers=h)
    if ok(r, "POST /modules/"):
        state["module_id"] = r.json().get("id")

    r = get("/modules/", params={"course_id": cid, "batch_name": "Batch-A"}, headers=h)
    ok(r, "GET /modules/")

    if state["module_id"]:
        mid = state["module_id"]
        r = post(f"/modules/{mid}/chapters", json_data={"title": "Chapter 1: Variables", "order": 1}, headers=h)
        if ok(r, f"POST /modules/{mid}/chapters"):
            state["chapter_id"] = r.json().get("id")


# ════════════════════════════════════════════════════════════════════════════
# 8. ASSIGNMENTS
# ════════════════════════════════════════════════════════════════════════════
def test_assignments():
    print("\n── ASSIGNMENTS ───────────────────────────────────────")
    h = auth_header("instructor")
    sh = auth_header("student")
    cid = state["course_id"]
    mid = state["module_id"]
    if not cid or not mid:
        print("  ⚠️  Skipped — no course_id or module_id")
        return

    r = get("/assignments/courses", headers=h)
    ok(r, "GET /assignments/courses")

    r = get("/assignments/batches", params={"course_id": cid}, headers=h)
    ok(r, "GET /assignments/batches")

    r = get("/assignments/modules", params={"course_id": cid, "batch_name": "Batch-A"}, headers=h)
    ok(r, "GET /assignments/modules")

    # Create assignment (multipart)
    form_data = {
        "course_id": (None, str(cid)),
        "batch_name": (None, "Batch-A"),
        "module_id": (None, str(mid)),
        "title": (None, "Assignment 1: Hello World"),
        "description": (None, "Write a Hello World program"),
        "expected_outcome": (None, "print('Hello World')"),
        "due_date": (None, "2026-07-30T23:59:00"),
    }
    r = requests.post(f"{BASE_URL}/assignments/", files=form_data, headers=h, timeout=30)
    if ok(r, "POST /assignments/"):
        state["assignment_id"] = r.json().get("id")

    r = get("/assignments/", params={"course_id": cid, "batch_name": "Batch-A"}, headers=h)
    ok(r, "GET /assignments/")

    if state["assignment_id"]:
        aid = state["assignment_id"]

        r = get(f"/assignments/{aid}", headers=h)
        ok(r, f"GET /assignments/{aid}")

        r = get(f"/assignments/{aid}/submissions", headers=h)
        ok(r, f"GET /assignments/{aid}/submissions")

        # Student views assignments
        r = get("/assignments/my/list", headers=sh)
        ok(r, "GET /assignments/my/list")

        r = get("/assignments/dashboard", headers=sh)
        ok(r, "GET /assignments/dashboard")

        # Student submits
        sub_data = {
            "submission_text": (None, "print('Hello World')"),
        }
        r = requests.post(f"{BASE_URL}/assignments/{aid}/submit", files=sub_data, headers=sh, timeout=30)
        if ok(r, f"POST /assignments/{aid}/submit"):
            state["assignment_submission_id"] = r.json().get("id")

        r = get(f"/assignments/{aid}/my-submission", headers=sh)
        ok(r, f"GET /assignments/{aid}/my-submission")

        # Instructor grades
        if state["assignment_submission_id"]:
            subid = state["assignment_submission_id"]
            r = put(
                f"/assignments/{aid}/submissions/{subid}/grade",
                data={"grade": "A", "feedback": "Great work!"},
                headers=h,
            )
            ok(r, f"PUT /assignments/{aid}/submissions/{subid}/grade")

        r = put(f"/assignments/{aid}", json_data={"description": "Updated description"}, headers=h)
        ok(r, f"PUT /assignments/{aid}")


# ════════════════════════════════════════════════════════════════════════════
# 9. TESTS (QUIZZES)
# ════════════════════════════════════════════════════════════════════════════
def test_tests():
    print("\n── TESTS (QUIZZES) ───────────────────────────────────")
    h = auth_header("instructor")
    sh = auth_header("student")
    cid = state["course_id"]
    mid = state["module_id"]
    if not cid or not mid:
        print("  ⚠️  Skipped — no course_id or module_id")
        return

    r = post("/tests/", json_data={
        "title": "Quiz 1: Python Basics",
        "course_id": cid,
        "batch_name": "Batch-A",
        "module_id": mid,
        "description": "Basic Python quiz",
        "start_time": "2026-06-01T09:00:00",
        "end_time": "2026-12-31T23:59:00",
        "questions": [
            {
                "text": "What is the output of print(2+2)?",
                "options": [
                    {"text": "4", "is_correct": True},
                    {"text": "22", "is_correct": False},
                    {"text": "Error", "is_correct": False},
                    {"text": "None", "is_correct": False},
                ],
            },
            {
                "text": "Which keyword defines a function in Python?",
                "options": [
                    {"text": "def", "is_correct": True},
                    {"text": "func", "is_correct": False},
                    {"text": "fun", "is_correct": False},
                    {"text": "function", "is_correct": False},
                ],
            },
        ],
    }, headers=h)
    if ok(r, "POST /tests/"):
        state["test_id"] = r.json().get("id")
        questions = r.json().get("questions", [])
        state["test_questions"] = questions

    if state["test_id"]:
        tid = state["test_id"]

        r = put(f"/tests/{tid}", json_data={"description": "Updated quiz description"}, headers=h)
        ok(r, f"PUT /tests/{tid}")

        r = get(f"/tests/{tid}/details", headers=h)
        ok(r, f"GET /tests/{tid}/details")

        # Student starts test
        r = post(f"/tests/{tid}/start", headers=sh)
        if ok(r, f"POST /tests/{tid}/start"):
            state["test_submission_id"] = r.json().get("submission_id") or r.json().get("id")

        # Student submits test
        questions = state.get("test_questions", [])
        answers = []
        for q in questions:
            opts = q.get("options", [])
            if opts:
                answers.append({"question_id": q["id"], "selected_option_id": opts[0]["id"]})

        if answers:
            r = post(f"/tests/{tid}/submit", json_data={"answers": answers}, headers=sh)
            ok(r, f"POST /tests/{tid}/submit")

        # Instructor reviews submission
        if state["test_submission_id"]:
            subid = state["test_submission_id"]
            r = get(f"/tests/{tid}/submission/{subid}", headers=h)
            ok(r, f"GET /tests/{tid}/submission/{subid}")


# ════════════════════════════════════════════════════════════════════════════
# 10. DASHBOARD
# ════════════════════════════════════════════════════════════════════════════
def test_dashboard():
    print("\n── DASHBOARD ─────────────────────────────────────────")
    ih = auth_header("instructor")
    sh = auth_header("student")
    ah = auth_header("admin")

    r = get("/dashboard/courses", headers=ih)
    ok(r, "GET /dashboard/courses")

    r = get("/dashboard/classes-summary", headers=ih)
    ok(r, "GET /dashboard/classes-summary")

    r = get("/dashboard/admin/overview", headers=ah)
    ok(r, "GET /dashboard/admin/overview")

    r = get("/dashboard/admin/students", headers=ah)
    ok(r, "GET /dashboard/admin/students")

    r = get("/dashboard/admin/instructors", headers=ah)
    ok(r, "GET /dashboard/admin/instructors")

    r = get("/dashboard/admin/courses", headers=ah)
    ok(r, "GET /dashboard/admin/courses")

    r = get("/dashboard/admin/live-sessions", headers=ah)
    ok(r, "GET /dashboard/admin/live-sessions")

    r = get("/dashboard/admin/", headers=ih)
    ok(r, "GET /dashboard/admin/ (instructor)")

    r = get("/dashboard/student/overview", headers=sh)
    ok(r, "GET /dashboard/student/overview")

    r = get("/dashboard/student/courses", headers=sh)
    ok(r, "GET /dashboard/student/courses")

    r = get("/dashboard/student/live-classes", headers=sh)
    ok(r, "GET /dashboard/student/live-classes")

    r = get("/dashboard/student/attendance", headers=sh)
    ok(r, "GET /dashboard/student/attendance")

    r = get("/student/dashboard", headers=sh)
    ok(r, "GET /student/dashboard")

    r = get("/student/materials", headers=sh)
    ok(r, "GET /student/materials")

    r = get("/student/assignments", headers=sh)
    ok(r, "GET /student/assignments")

    r = get("/student/tests", headers=sh)
    ok(r, "GET /student/tests")

    r = get("/student/certificates", headers=sh)
    ok(r, "GET /student/certificates")

    r = get("/instructor/dashboard", headers=ih)
    ok(r, "GET /instructor/dashboard")


# ════════════════════════════════════════════════════════════════════════════
# 11. SCHEDULE
# ════════════════════════════════════════════════════════════════════════════
def test_schedule():
    print("\n── SCHEDULE ──────────────────────────────────────────")
    h = auth_header("instructor")
    cid = state["course_id"]
    if not cid:
        print("  ⚠️  Skipped — no course_id")
        return

    params = {"course_id": cid, "batch_name": "Batch-A"}
    r = get("/schedule/", params=params, headers=h)
    ok(r, "GET /schedule/")

    r = get("/schedule/upcoming", params=params, headers=h)
    ok(r, "GET /schedule/upcoming")


# ════════════════════════════════════════════════════════════════════════════
# 12. BATCH ANALYTICS
# ════════════════════════════════════════════════════════════════════════════
def test_batch_analytics():
    print("\n── BATCH ANALYTICS ───────────────────────────────────")
    h = auth_header("instructor")
    cid = state["course_id"]
    if not cid:
        print("  ⚠️  Skipped — no course_id")
        return

    r = get(f"/batches/{cid}/list", headers=h)
    ok(r, f"GET /batches/{cid}/list")

    r = get(f"/batches/{cid}/Batch-A/overview", headers=h)
    ok(r, f"GET /batches/{cid}/Batch-A/overview")


# ════════════════════════════════════════════════════════════════════════════
# 13. CHAT / Q&A (Batch Feed)
# ════════════════════════════════════════════════════════════════════════════
def test_chat():
    print("\n── CHAT / Q&A (BATCH FEED) ───────────────────────────")
    h = auth_header("instructor")
    cid = state["course_id"]
    if not cid:
        print("  ⚠️  Skipped — no course_id")
        return

    r = post(f"/chat/{cid}/Batch-A", json_data={
        "course_id": cid,
        "batch_name": "Batch-A",
        "content": "Welcome to the batch! Ask your doubts here.",
    }, headers=h)
    if ok(r, f"POST /chat/{cid}/Batch-A"):
        state["chat_post_id"] = r.json().get("id")

    r = get(f"/chat/{cid}/Batch-A", headers=h)
    ok(r, f"GET /chat/{cid}/Batch-A")

    if state["chat_post_id"]:
        pid = state["chat_post_id"]

        r = get(f"/chat/{cid}/Batch-A/{pid}", headers=h)
        ok(r, f"GET /chat/{cid}/Batch-A/{pid}")

        r = post(f"/chat/{cid}/Batch-A/{pid}/replies",
                 json_data={"content": "Thank you sir!"}, headers=auth_header("student"))
        ok(r, f"POST /chat/{cid}/Batch-A/{pid}/replies")

        r = post(f"/chat/{cid}/Batch-A/{pid}/like", headers=auth_header("student"))
        ok(r, f"POST /chat/{cid}/Batch-A/{pid}/like (toggle)")

        r = post(f"/chat/{cid}/Batch-A/{pid}/bookmark", headers=auth_header("student"))
        ok(r, f"POST /chat/{cid}/Batch-A/{pid}/bookmark (toggle)")

        r = get(f"/chat/{cid}/Batch-A/bookmarks/my", headers=auth_header("student"))
        ok(r, f"GET /chat/{cid}/Batch-A/bookmarks/my")

        r = post(f"/chat/{cid}/Batch-A/{pid}/pin", headers=h)
        ok(r, f"POST /chat/{cid}/Batch-A/{pid}/pin (toggle)")


# ════════════════════════════════════════════════════════════════════════════
# 14. COURSE Q&A
# ════════════════════════════════════════════════════════════════════════════
def test_course_qa():
    print("\n── COURSE Q&A ────────────────────────────────────────")
    sh = auth_header("student")
    h = auth_header("instructor")
    cid = state["course_id"]
    if not cid:
        print("  ⚠️  Skipped — no course_id")
        return

    r = post(f"/api/courses/{cid}/qa", params={"batch_name": "Batch-A"}, json_data={
        "title": "How do I run Python?",
        "description": "I installed Python but don't know how to run it.",
        "visibility": "public",
    }, headers=sh)
    if ok(r, f"POST /api/courses/{cid}/qa"):
        state["qa_post_id"] = r.json().get("id")

    r = get(f"/api/courses/{cid}/qa", params={"batch_name": "Batch-A"}, headers=sh)
    ok(r, f"GET /api/courses/{cid}/qa")

    if state["qa_post_id"]:
        qid = state["qa_post_id"]

        r = post(f"/api/courses/{cid}/qa/{qid}/like", headers=sh)
        ok(r, f"POST /api/courses/{cid}/qa/{qid}/like")

        r = patch(f"/api/courses/{cid}/qa/{qid}/bookmark", headers=sh)
        ok(r, f"PATCH /api/courses/{cid}/qa/{qid}/bookmark")

        r = post(f"/api/courses/{cid}/qa/{qid}/replies",
                 json_data={"content": "Open terminal and type python filename.py"}, headers=h)
        ok(r, f"POST /api/courses/{cid}/qa/{qid}/replies")

        r = get(f"/api/courses/{cid}/qa/{qid}/replies", headers=sh)
        ok(r, f"GET /api/courses/{cid}/qa/{qid}/replies")

        r = patch(f"/api/courses/{cid}/qa/{qid}/pin", headers=h)
        ok(r, f"PATCH /api/courses/{cid}/qa/{qid}/pin")

        r = patch(f"/api/courses/{cid}/qa/{qid}/visibility",
                  json_data={"visibility": "public"}, headers=h)
        ok(r, f"PATCH /api/courses/{cid}/qa/{qid}/visibility")


# ════════════════════════════════════════════════════════════════════════════
# 15. DM CHAT
# ════════════════════════════════════════════════════════════════════════════
def test_dm_chat():
    print("\n── DM CHAT ───────────────────────────────────────────")
    sh = auth_header("student")
    uid = state.get("instructor_user_id")

    if not uid:
        print("  ⚠️  Skipped — no instructor_user_id to DM")
        return

    r = post("/api/chats/conversations", json_data={"user_id": uid}, headers=sh)
    if ok(r, "POST /api/chats/conversations"):
        state["dm_conversation_id"] = r.json().get("id")

    r = get("/api/chats/conversations", headers=sh)
    ok(r, "GET /api/chats/conversations")

    if state["dm_conversation_id"]:
        cid = state["dm_conversation_id"]

        r = post(f"/api/chats/conversations/{cid}/messages",
                 json_data={"text": "Hello sir, I have a question about the assignment."}, headers=sh)
        msg_id = None
        if ok(r, f"POST /api/chats/conversations/{cid}/messages"):
            msg_id = r.json().get("id")

        r = get(f"/api/chats/conversations/{cid}/messages", headers=sh)
        ok(r, f"GET /api/chats/conversations/{cid}/messages")

        r = patch(f"/api/chats/conversations/{cid}/read", headers=sh)
        ok(r, f"PATCH /api/chats/conversations/{cid}/read")

        if msg_id:
            r = post(f"/api/chats/messages/{msg_id}/like", headers=auth_header("instructor"))
            ok(r, f"POST /api/chats/messages/{msg_id}/like")

            r = patch(f"/api/chats/messages/{msg_id}/bookmark", headers=sh)
            ok(r, f"PATCH /api/chats/messages/{msg_id}/bookmark")


# ════════════════════════════════════════════════════════════════════════════
# 16. GROUP CHAT
# ════════════════════════════════════════════════════════════════════════════
def test_group_chat():
    print("\n── GROUP CHAT ────────────────────────────────────────")
    h = auth_header("instructor")
    cid = state["course_id"]
    if not cid:
        print("  ⚠️  Skipped — no course_id")
        return

    r = get("/api/chats/groups/by-batch", params={"course_id": cid, "batch_name": "Batch-A"}, headers=h)
    if ok(r, "GET /api/chats/groups/by-batch"):
        state["group_id"] = r.json().get("group_id") or r.json().get("id")

    if state["group_id"]:
        gid = state["group_id"]

        r = post(f"/api/chats/groups/{gid}/messages",
                 json_data={"text": "Good morning batch! Today we cover loops."}, headers=h)
        gmsg_id = None
        if ok(r, f"POST /api/chats/groups/{gid}/messages"):
            gmsg_id = r.json().get("id")

        r = get(f"/api/chats/groups/{gid}/messages", headers=h)
        ok(r, f"GET /api/chats/groups/{gid}/messages")

        r = get(f"/api/chats/groups/{gid}/members", headers=h)
        ok(r, f"GET /api/chats/groups/{gid}/members")

        r = patch(f"/api/chats/groups/{gid}/read", headers=auth_header("student"))
        ok(r, f"PATCH /api/chats/groups/{gid}/read")

        if gmsg_id:
            r = post(f"/api/chats/groups/messages/{gmsg_id}/like", headers=auth_header("student"))
            ok(r, f"POST /api/chats/groups/messages/{gmsg_id}/like")

            r = patch(f"/api/chats/groups/messages/{gmsg_id}/bookmark", headers=auth_header("student"))
            ok(r, f"PATCH /api/chats/groups/messages/{gmsg_id}/bookmark")

            r = patch(f"/api/chats/groups/{gid}/messages/{gmsg_id}/pin", headers=h)
            ok(r, f"PATCH /api/chats/groups/{gid}/messages/{gmsg_id}/pin")


# ════════════════════════════════════════════════════════════════════════════
# 17. NOTIFICATIONS
# ════════════════════════════════════════════════════════════════════════════
def test_notifications():
    print("\n── NOTIFICATIONS ─────────────────────────────────────")
    h = auth_header("instructor")

    r = get("/notifications/", headers=h)
    if ok(r, "GET /notifications/"):
        data = r.json()
        # Handle grouped or flat response
        items = data if isinstance(data, list) else data.get("today", []) or data.get("notifications", [])
        if items:
            state["notification_id"] = items[0].get("id")

    r = patch("/notifications/read-all", headers=h)
    ok(r, "PATCH /notifications/read-all")

    if state["notification_id"]:
        nid = state["notification_id"]
        r = patch(f"/notifications/{nid}/read", headers=h)
        ok(r, f"PATCH /notifications/{nid}/read")

        r = delete(f"/notifications/{nid}", headers=h)
        ok(r, f"DELETE /notifications/{nid}")


# ════════════════════════════════════════════════════════════════════════════
# 18. INSTRUCTOR APIs
# ════════════════════════════════════════════════════════════════════════════
def test_instructor_apis():
    print("\n── INSTRUCTOR APIs ───────────────────────────────────")
    h = auth_header("instructor")
    cid = state["course_id"]

    r = get("/instructor/sessions", params={"course_id": cid, "batch_name": "Batch-A"} if cid else {}, headers=h)
    ok(r, "GET /instructor/sessions")

    r = get("/instructor/assignment-submissions", params={"course_id": cid} if cid else {}, headers=h)
    ok(r, "GET /instructor/assignment-submissions")

    r = get("/instructor/test-results", params={"course_id": cid} if cid else {}, headers=h)
    ok(r, "GET /instructor/test-results")


# ════════════════════════════════════════════════════════════════════════════
# 19. RESOURCES
# ════════════════════════════════════════════════════════════════════════════
def test_resources():
    print("\n── RESOURCES ─────────────────────────────────────────")
    h = auth_header("instructor")

    r = get("/resources", headers=h)
    ok(r, "GET /resources")

    # Chapter resources (file upload — skipped automatically if no file)
    # Uncomment and provide a real file path to test:
    # chid = state["chapter_id"]
    # if chid:
    #     with open("/path/to/test.pdf", "rb") as f:
    #         r = requests.post(f"{BASE_URL}/chapter-resources/{chid}",
    #                           files={"files": f}, headers=h, timeout=30)
    #         ok(r, f"POST /chapter-resources/{chid}")


# ════════════════════════════════════════════════════════════════════════════
# 20. USER PROFILE
# ════════════════════════════════════════════════════════════════════════════
def test_user_profile():
    print("\n── USER PROFILE ──────────────────────────────────────")
    h = auth_header("instructor")
    uid = state.get("student_user_id")
    if not uid:
        print("  ⚠️  Skipped — no student_user_id")
        return

    r = get(f"/api/users/{uid}/profile", headers=h)
    ok(r, f"GET /api/users/{uid}/profile")

    r = get(f"/api/users/{uid}/avatar")
    ok(r, f"GET /api/users/{uid}/avatar")

    cid = state["course_id"]
    if cid:
        r = get(f"/api/courses/{cid}/members", params={"batch_name": "Batch-A"}, headers=h)
        ok(r, f"GET /api/courses/{cid}/members")


# ════════════════════════════════════════════════════════════════════════════
# 21. CLEANUP (optional — delete created course)
# ════════════════════════════════════════════════════════════════════════════
def test_cleanup():
    print("\n── CLEANUP ───────────────────────────────────────────")
    h = auth_header("instructor")

    if state["assignment_id"]:
        r = delete(f"/assignments/{state['assignment_id']}", headers=h)
        ok(r, f"DELETE /assignments/{state['assignment_id']}")

    if state["classroom_id"]:
        r = delete(f"/classrooms/{state['classroom_id']}", headers=h)
        ok(r, f"DELETE /classrooms/{state['classroom_id']}")

    if state["course_id"]:
        r = delete(f"/courses/{state['course_id']}", headers=h)
        ok(r, f"DELETE /courses/{state['course_id']}")


# ════════════════════════════════════════════════════════════════════════════
# RUNNER
# ════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("=" * 60)
    print("  LMS Backend Automated Test Suite")
    print(f"  Target: {BASE_URL}")
    print("=" * 60)

    steps = [
        test_auth,
        test_courses,
        test_classrooms,
        test_enrollment,
        test_sessions,
        test_attendance,
        test_modules,
        test_assignments,
        test_tests,
        test_dashboard,
        test_schedule,
        test_batch_analytics,
        test_chat,
        test_course_qa,
        test_dm_chat,
        test_group_chat,
        test_notifications,
        test_instructor_apis,
        test_resources,
        test_user_profile,
        test_cleanup,
    ]

    for step in steps:
        try:
            step()
        except Exception as e:
            print(f"  💥 EXCEPTION in {step.__name__}: {e}")

    print("\n" + "=" * 60)
    print("  Test run complete. Review ✅/❌ above.")
    print("=" * 60)