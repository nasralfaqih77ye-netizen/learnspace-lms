import os
import psycopg
from dotenv import load_dotenv
from app import app, DB_CONFIG
from qa_helpers import qa_client

load_dotenv(".env")
school_id = None
admin_id = None
course_id = None
teacher_id = None
student_id = None
section_id = None
lesson_id = None

def check(condition, label):
    if not condition:
        raise AssertionError(label)
    print("PASS:", label)

try:
    with psycopg.connect(**DB_CONFIG) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM schools WHERE status='active' ORDER BY id LIMIT 1")
            school = cur.fetchone()
            check(school is not None, "active school exists")
            school_id = school[0]
            cur.execute("SELECT id FROM users WHERE school_id=%s AND role='school_admin' AND is_active=TRUE LIMIT 1", (school_id,))
            admin = cur.fetchone()
            check(admin is not None, "school administrator exists")
            admin_id = admin[0]
            cur.execute("""
                INSERT INTO users (name,email,password_hash,role,school_id,is_active)
                VALUES ('QA Learning Instructor','qa-learning-instructor@example.test','test-hash','instructor',%s,TRUE)
                RETURNING id
            """, (school_id,))
            teacher_id = cur.fetchone()[0]
            cur.execute("""
                INSERT INTO users (name,email,password_hash,role,school_id,is_active)
                VALUES ('QA Learning Student','qa-learning-student@example.test','test-hash','student',%s,TRUE)
                RETURNING id
            """, (school_id,))
            student_id = cur.fetchone()[0]
            cur.execute("""
                INSERT INTO courses (title,category,duration,level,school_id,description,status)
                VALUES ('QA Learning Content Course','Development','2 weeks','Beginner',%s,'QA course','published')
                RETURNING id
            """, (school_id,))
            course_id = cur.fetchone()[0]
            cur.execute("INSERT INTO course_instructors (school_id,course_id,instructor_id,assigned_by) VALUES (%s,%s,%s,%s)",
                        (school_id,course_id,teacher_id,admin_id))
            cur.execute("INSERT INTO enrollments (school_id,course_id,student_id,enrolled_by) VALUES (%s,%s,%s,%s)",
                        (school_id,course_id,student_id,admin_id))

    client = qa_client(admin_id)
    with client.session_transaction() as sess:
        sess["user_id"] = admin_id
    response = client.post(f"/api/content/courses/{course_id}/sections", json={
        "title":"QA Section","description":"Section description","sort_order":0,"is_published":True
    })
    check(response.status_code == 201, "school admin creates section")
    section_id = response.get_json()["id"]

    response = client.post(f"/api/content/sections/{section_id}/lessons", json={
        "title":"QA Published Lesson","lesson_type":"text","content":"Lesson body for integration test.",
        "video_url":"","resource_url":"","duration_minutes":8,"sort_order":0,"status":"published"
    })
    check(response.status_code == 201, "school admin creates published lesson")
    lesson_id = response.get_json()["id"]

    response = client.get(f"/api/content/courses/{course_id}/outline")
    check(response.status_code == 200 and len(response.get_json()["sections"]) == 1, "manager retrieves course outline")

    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = teacher_id
    response = client.get(f"/api/content/courses/{course_id}/outline")
    check(response.status_code == 200, "assigned instructor can manage course content")

    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = student_id
    response = client.get(f"/api/student/courses/{course_id}/content")
    check(response.status_code == 200, "enrolled student can view published lessons")
    payload = response.get_json()
    check(payload["progress"]["total_lessons"] == 1, "student progress totals are calculated")
    check(len(payload["sections"][0]["lessons"]) == 1, "student sees published lesson")
    response = client.post(f"/api/student/lessons/{lesson_id}/complete", json={})
    check(response.status_code == 200, "student can mark lesson completed")
    response = client.get(f"/api/student/courses/{course_id}/content")
    check(response.get_json()["progress"]["completed_lessons"] == 1, "completed progress is persisted")

    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = admin_id
    response = client.post(f"/api/content/courses/{course_id}/sections", json={
        "title":"Invalid Section","sort_order":-1
    })
    check(response.status_code == 400, "invalid section order is rejected")

    print("ALL LEARNING CONTENT INTEGRATION TESTS PASSED")
finally:
    if course_id:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM courses WHERE id=%s AND school_id=%s", (course_id, school_id))
                if teacher_id:
                    cur.execute("DELETE FROM users WHERE id=%s", (teacher_id,))
                if student_id:
                    cur.execute("DELETE FROM users WHERE id=%s", (student_id,))
        print("QA course and users cleaned up.")




