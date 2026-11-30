import psycopg
from app import app, DB_CONFIG

def check(value, message):
    assert value, message
    print("PASS:", message)

school_id=admin_id=student_id=course_id=None
try:
    with psycopg.connect(**DB_CONFIG) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM schools WHERE status='active' ORDER BY id LIMIT 1")
            school_id=cur.fetchone()[0]
            cur.execute("SELECT id FROM users WHERE school_id=%s AND role='school_admin' AND is_active=TRUE LIMIT 1",(school_id,))
            admin_id=cur.fetchone()[0]
            cur.execute("INSERT INTO users(name,email,password_hash,role,school_id,is_active) VALUES('QA Reports Student','qa-reports-student@example.test','x','student',%s,TRUE) RETURNING id",(school_id,))
            student_id=cur.fetchone()[0]
            cur.execute("INSERT INTO courses(title,category,duration,level,school_id,description,status) VALUES('QA Reports Course','Development','1 week','Beginner',%s,'QA','published') RETURNING id",(school_id,))
            course_id=cur.fetchone()[0]
            cur.execute("INSERT INTO enrollments(school_id,course_id,student_id,enrolled_by) VALUES(%s,%s,%s,%s)",(school_id,course_id,student_id,admin_id))
    client=app.test_client()
    # Session + CSRF token lifecycle
    with client.session_transaction() as s:s["user_id"]=admin_id;s.permanent=True
    token=client.get("/api/csrf-token")
    check(token.status_code==200 and token.json.get("csrf_token"),"CSRF token endpoint")
    check(client.post(f"/api/workflow/courses/{course_id}/assignments",json={"title":"Blocked without token"}).status_code==403,"unsafe session request blocked without CSRF token")
    r=client.post(f"/api/workflow/courses/{course_id}/assignments",json={"title":"Authorized test assignment"},headers={"X-CSRF-Token":token.json["csrf_token"]})
    check(r.status_code==201,r.json)
    for kind in ("courses","students","grades","assessments"):
        report=client.get("/api/school-admin/analytics/report?type="+kind)
        check(report.status_code==200 and report.mimetype=="text/csv" and len(report.data)>30,"CSV report export: "+kind)
    for fmt,mime in (("xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),("pdf","application/pdf")):
        report=client.get("/api/school-admin/analytics/report?type=courses&format="+fmt)
        check(report.status_code==200 and report.mimetype==mime and len(report.data)>500,""+fmt.upper()+" report export")
    check(client.get("/api/school-admin/analytics/report?type=courses&format=invalid").status_code==400,"invalid report format rejected")
    check(client.get("/api/school-admin/analytics/report?type=invalid").status_code==400,"invalid report type rejected")
    with client.session_transaction() as s:s.clear();s["user_id"]=student_id
    check(client.get("/api/school-admin/analytics/report?type=courses").status_code==403,"student blocked from school reports")
    check(client.get("/api/student/certificates/999999/pdf").status_code==404,"certificate PDF ownership enforced")
    print("ALL PHASE 10/11 TESTS PASSED")
finally:
    if course_id:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM courses WHERE id=%s AND school_id=%s",(course_id,school_id))
                cur.execute("DELETE FROM users WHERE id=%s",(student_id,))
        print("QA records cleaned.")
