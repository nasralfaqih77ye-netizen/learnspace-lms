from app import app, DB_CONFIG
from qa_helpers import qa_client
import psycopg

def check(condition, message):
    if not condition:
        raise AssertionError(message)

with psycopg.connect(**DB_CONFIG) as conn:
    with conn.cursor() as cur:
        # Make this QA fixture repeatable after interrupted test runs.
        cur.execute("SELECT id FROM schools WHERE slug IN ('course-qa-school','other-course-qa-school')")
        stale_school_ids=[row[0] for row in cur.fetchall()]
        if stale_school_ids:
            cur.execute("DELETE FROM schools WHERE id = ANY(%s)", (stale_school_ids,))
        cur.execute("DELETE FROM users WHERE email = ANY(%s)", ([
            'qa-admin@course-qa.invalid','qa-teacher@course-qa.invalid',
            'qa-student@course-qa.invalid','other-qa-teacher@course-qa.invalid'
        ],))
        cur.execute("""
            INSERT INTO schools (name, slug, email, status)
            VALUES ('Course QA School', 'course-qa-school', 'qa@course-qa.invalid', 'active')
            RETURNING id
        """)
        school_id = cur.fetchone()[0]
        ids = {}
        for name, role, email in [
            ('QA Admin', 'school_admin', 'qa-admin@course-qa.invalid'),
            ('QA Teacher', 'instructor', 'qa-teacher@course-qa.invalid'),
            ('QA Student', 'student', 'qa-student@course-qa.invalid'),
        ]:
            cur.execute("""
                INSERT INTO users (name,email,password_hash,role,school_id,is_active)
                VALUES (%s,%s,'test-hash',%s,%s,TRUE) RETURNING id
            """, (name,email,role,school_id))
            ids[role] = cur.fetchone()[0]
        cur.execute("""
            INSERT INTO schools (name,slug,email,status)
            VALUES ('Other QA School','other-course-qa-school','other@course-qa.invalid','active')
            RETURNING id
        """)
        other_school_id = cur.fetchone()[0]
        cur.execute("""
            INSERT INTO users (name,email,password_hash,role,school_id,is_active)
            VALUES ('Other QA Teacher','other-qa-teacher@course-qa.invalid','test-hash','instructor',%s,TRUE)
            RETURNING id
        """, (other_school_id,))
        other_teacher_id = cur.fetchone()[0]

client = qa_client(ids['school_admin'])
with client.session_transaction() as s:
    s['user_id'] = ids['school_admin']
    s['user_role'] = 'school_admin'

course_id = None
try:
    listed = client.get('/api/school-admin/courses')
    check(listed.status_code == 200, f"course list {listed.status_code}: {listed.get_json()}")
    print("COURSE LIST:", listed.status_code)

    created = client.post('/api/school-admin/courses', json={
        'title':'QA Course Management Test',
        'category':'Programming',
        'duration':'4 weeks',
        'level':'Beginner',
        'description':'Temporary course for automated integration tests.',
        'status':'published',
    })
    check(created.status_code == 201, f"create {created.status_code}: {created.get_json()}")
    course_id = created.get_json()['course']['id']
    print("CREATE COURSE:", created.status_code)

    updated = client.put(f'/api/school-admin/courses/{course_id}', json={
        'title':'QA Course Management Updated',
        'category':'Programming',
        'duration':'5 weeks',
        'level':'Intermediate',
        'description':'Updated test description.',
        'status':'published',
    })
    check(updated.status_code == 200, f"update {updated.status_code}: {updated.get_json()}")
    print("UPDATE COURSE:", updated.status_code)

    assigned = client.post(f'/api/school-admin/courses/{course_id}/instructors', json={'instructor_id':ids['instructor']})
    check(assigned.status_code == 201, f"assign {assigned.status_code}: {assigned.get_json()}")
    print("ASSIGN TEACHER:", assigned.status_code)

    wrong_teacher = client.post(f'/api/school-admin/courses/{course_id}/instructors', json={'instructor_id':other_teacher_id})
    check(wrong_teacher.status_code == 404, f"cross-school teacher accepted: {wrong_teacher.status_code}")
    print("CROSS-SCHOOL TEACHER BLOCKED:", wrong_teacher.status_code)

    enrolled = client.post(f'/api/school-admin/courses/{course_id}/enrollments', json={'student_id':ids['student']})
    check(enrolled.status_code == 201, f"admin enroll {enrolled.status_code}: {enrolled.get_json()}")
    print("ADMIN ENROLL STUDENT:", enrolled.status_code)

    enrollments = client.get(f'/api/school-admin/courses/{course_id}/enrollments')
    check(enrollments.status_code == 200 and len(enrollments.get_json()) == 1, "enrollment list mismatch")
    print("LIST ENROLLMENTS:", enrollments.status_code)

    with client.session_transaction() as s:
        s.clear()
        s['user_id'] = ids['instructor']
        s['user_role'] = 'instructor'
    teacher_courses = client.get('/api/instructor/courses')
    check(teacher_courses.status_code == 200 and any(c['id'] == course_id for c in teacher_courses.get_json()), "instructor course view failed")
    print("INSTRUCTOR COURSE VIEW:", teacher_courses.status_code)

    with client.session_transaction() as s:
        s.clear()
        s['user_id'] = ids['student']
        s['user_role'] = 'student'
    student_courses = client.get('/api/student/courses')
    check(student_courses.status_code == 200 and any(c['id'] == course_id for c in student_courses.get_json()), "student enrolled courses view failed")
    print("STUDENT ENROLLED COURSES:", student_courses.status_code)

    catalog = client.get('/api/student/catalog')
    check(catalog.status_code == 200 and any(c['id'] == course_id for c in catalog.get_json()), "student catalog failed")
    print("STUDENT COURSE CATALOG:", catalog.status_code)

    duplicate = client.post('/api/student/enrollments', json={'course_id':course_id})
    check(duplicate.status_code == 409, f"duplicate enrollment not blocked: {duplicate.status_code}")
    print("DUPLICATE ENROLLMENT BLOCKED:", duplicate.status_code)

    with client.session_transaction() as s:
        s.clear()
        s['user_id'] = ids['school_admin']
        s['user_role'] = 'school_admin'
    wrong_school = client.put(f'/api/school-admin/courses/{course_id + 99999}', json={
        'title':'Unauthorized','category':'Programming','duration':'1 week',
        'level':'Beginner','description':'','status':'draft'
    })
    check(wrong_school.status_code == 404, "cross-school or unknown course update was not blocked")
    print("OUT-OF-SCHOOL COURSE ACCESS BLOCKED:", wrong_school.status_code)

    archived = client.delete(f'/api/school-admin/courses/{course_id}')
    check(archived.status_code == 200, f"archive {archived.status_code}")
    print("ARCHIVE COURSE:", archived.status_code)
    print("ALL COURSE / ASSIGNMENT / ENROLLMENT INTEGRATION TESTS PASSED")
finally:
    with psycopg.connect(**DB_CONFIG) as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM schools WHERE id=%s", (school_id,))
            cur.execute("DELETE FROM schools WHERE id=%s", (other_school_id,))




