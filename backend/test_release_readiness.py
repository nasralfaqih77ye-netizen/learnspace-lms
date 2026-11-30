import psycopg
from app import app, DB_CONFIG
from qa_helpers import qa_client

school_id=admin_id=student_id=course_id=section_id=lesson_id=None
try:
 with psycopg.connect(**DB_CONFIG) as conn:
  with conn.cursor() as cur:
   cur.execute("SELECT id FROM schools WHERE status='active' ORDER BY id LIMIT 1");school_id=cur.fetchone()[0]
   cur.execute("SELECT id FROM users WHERE school_id=%s AND role='school_admin' AND is_active=TRUE LIMIT 1",(school_id,));admin_id=cur.fetchone()[0]
   cur.execute("INSERT INTO users(name,email,password_hash,role,school_id,is_active) VALUES('QA Release Student','qa-release-student@example.test','x','student',%s,TRUE) RETURNING id",(school_id,));student_id=cur.fetchone()[0]
   cur.execute("INSERT INTO courses(title,category,duration,level,school_id,description,status) VALUES('QA Certificate Course','Development','1 week','Beginner',%s,'QA','published') RETURNING id",(school_id,));course_id=cur.fetchone()[0]
   cur.execute("INSERT INTO enrollments(school_id,course_id,student_id,enrolled_by) VALUES(%s,%s,%s,%s)",(school_id,course_id,student_id,admin_id))
 client=qa_client(student_id)
 with client.session_transaction() as s:s["user_id"]=student_id
 r=client.get("/api/health");assert r.status_code==200 and r.json["database"]=="connected";print("PASS: health check and DB connectivity")
 assert r.headers.get("X-Content-Type-Options")=="nosniff";print("PASS: security response headers")
 r=client.get("/api/student/progress");assert r.status_code==200;print("PASS: student progress endpoint")
 client=qa_client(admin_id)
 r=client.post(f"/api/content/courses/{course_id}/sections",json={"title":"Release Section","is_published":True});assert r.status_code==201,r.json;section_id=r.json["id"]
 r=client.post(f"/api/content/sections/{section_id}/lessons",json={"title":"Release Lesson","lesson_type":"text","content":"Complete me","status":"published"});assert r.status_code==201,r.json;lesson_id=r.json["id"]
 client=qa_client(student_id)
 r=client.post(f"/api/student/lessons/{lesson_id}/complete",json={});assert r.status_code==200,r.json;print("PASS: lesson completion")
 r=client.post("/api/student/certificates",json={"course_id":course_id});assert r.status_code==200,r.json;code=r.json["certificate_code"];cert_id=r.json["id"];print("PASS: certificate issuance")
 r=client.get(f"/api/student/certificates/{cert_id}/pdf");assert r.status_code==200 and r.mimetype=="application/pdf" and len(r.data)>500;print("PASS: certificate PDF download")
 r=client.get("/api/certificates/verify/"+code);assert r.status_code==200 and r.json["valid"];print("PASS: public certificate verification")
 with client.session_transaction() as s:s.clear()
 r=client.get("/api/school-admin/analytics");assert r.status_code==401;print("PASS: unauthenticated analytics blocked")
 print("ALL RELEASE READINESS CHECKS PASSED")
finally:
 if course_id:
  with psycopg.connect(**DB_CONFIG) as conn:
   with conn.cursor() as cur:
    cur.execute("DELETE FROM courses WHERE id=%s AND school_id=%s",(course_id,school_id))
    cur.execute("DELETE FROM users WHERE id=%s",(student_id,))
  print("QA release records cleaned.")





