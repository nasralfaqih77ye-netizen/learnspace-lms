import psycopg
from app import app, DB_CONFIG
from qa_helpers import qa_client

def ok(condition, label):
    if not condition: raise AssertionError(label)
    print("PASS:", label)

school_id=admin_id=teacher_id=student_id=course_id=assignment_id=None
try:
    with psycopg.connect(**DB_CONFIG) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM schools WHERE status='active' ORDER BY id LIMIT 1")
            school_id=cur.fetchone()[0]
            cur.execute("SELECT id FROM users WHERE school_id=%s AND role='school_admin' AND is_active=TRUE LIMIT 1",(school_id,))
            admin_id=cur.fetchone()[0]
            cur.execute("INSERT INTO users(name,email,password_hash,role,school_id,is_active) VALUES('QA Flow Teacher','qa-flow-t@example.test','x','instructor',%s,TRUE) RETURNING id",(school_id,))
            teacher_id=cur.fetchone()[0]
            cur.execute("INSERT INTO users(name,email,password_hash,role,school_id,is_active) VALUES('QA Flow Student','qa-flow-s@example.test','x','student',%s,TRUE) RETURNING id",(school_id,))
            student_id=cur.fetchone()[0]
            cur.execute("INSERT INTO courses(title,category,duration,level,school_id,description,status) VALUES('QA Workflows','Development','1 week','Beginner',%s,'QA','published') RETURNING id",(school_id,))
            course_id=cur.fetchone()[0]
            cur.execute("INSERT INTO course_instructors(school_id,course_id,instructor_id,assigned_by) VALUES(%s,%s,%s,%s)",(school_id,course_id,teacher_id,admin_id))
            cur.execute("INSERT INTO enrollments(school_id,course_id,student_id,enrolled_by) VALUES(%s,%s,%s,%s)",(school_id,course_id,student_id,admin_id))
    client=qa_client(admin_id)
    r=client.post(f"/api/workflow/courses/{course_id}/assignments",json={"title":"QA Assignment","instructions":"Write a short answer","max_score":20,"status":"published"})
    ok(r.status_code==201,"admin creates assignment"); assignment_id=r.json["id"]
    r=client.get(f"/api/workflow/courses/{course_id}/assignments")
    ok(r.status_code==200 and len(r.json)==1,"manager lists assignments")
    client=qa_client(student_id)
    r=client.get(f"/api/workflow/courses/{course_id}/grades")
    ok(r.status_code==200 and r.json["summary"]["graded_items"]==0,"student gradebook scopes to own course and starts empty")
    r=client.get("/api/student/progress")
    ok(r.status_code==200 and len(r.json)==1 and r.json[0]["total_lessons"]==0,"student progress has correct empty-course counts")
    r=client.get(f"/api/workflow/courses/{course_id}/gradebook")
    ok(r.status_code==403,"student cannot access instructor gradebook report")
    r=client.get(f"/api/student/courses/{course_id}/assignments")
    ok(r.status_code==200 and len(r.json)==1,"student sees course assignments")
    r=client.post(f"/api/workflow/assignments/{assignment_id}/submissions",json={"submission_text":"My completed answer"})
    ok(r.status_code==201,"student submits assignment")
    submission_id=r.json["id"]
    client=qa_client(admin_id)
    r=client.get(f"/api/workflow/assignments/{assignment_id}/submissions")
    ok(r.status_code==200 and len(r.json)==1,"school admin can review submissions")
    client=qa_client(teacher_id)
    r=client.get(f"/api/workflow/assignments/{assignment_id}/submissions")
    ok(r.status_code==200 and len(r.json)==1,"assigned instructor reviews submissions")
    r=client.patch(f"/api/workflow/submissions/{submission_id}/grade",json={"score":18,"feedback":"Good work"})
    ok(r.status_code==200,"instructor grades submission")
    questions=[{"id":"q1","prompt":"Which is correct?","type":"mcq","points":2,"options":[{"id":"a","text":"A"},{"id":"b","text":"B"},{"id":"c","text":"C"},{"id":"d","text":"D"}],"correct_option_id":"b"}]
    client=qa_client(admin_id)
    r=client.post(f"/api/workflow/courses/{course_id}/quizzes",json={"title":"QA Quiz","questions":questions,"status":"published"})
    ok(r.status_code==201,"admin creates quiz"); quiz_id=r.json["id"]
    client=qa_client(student_id)
    r=client.get(f"/api/student/courses/{course_id}/quizzes")
    ok(r.status_code==200 and len(r.json)==1,"student sees published quizzes")
    r=client.get(f"/api/workflow/quizzes/{quiz_id}/attempts")
    ok(r.status_code==200 and "correct_option_id" not in r.json["quiz"]["questions"][0],"student cannot see answer key")
    attempt_id=r.json["attempt"]["id"]
    ok(r.json["attempt"]["answers"]=={},"new attempt starts with empty saved answers")
    r=client.put(f"/api/workflow/quizzes/{quiz_id}/attempts/{attempt_id}/answers",json={"answers":{"q1":"b"}})
    ok(r.status_code==200 and r.json["saved"] is True,"student autosaves quiz answers")
    r=client.get(f"/api/workflow/quizzes/{quiz_id}/attempts")
    ok(r.status_code==200 and r.json["attempt"]["id"]==attempt_id and r.json["attempt"]["answers"]=={"q1":"b"},"active attempt restores saved answers")
    r=client.put(f"/api/workflow/quizzes/{quiz_id}/attempts/{attempt_id}/answers",json={"answers":{"q1":"invalid-option"}})
    ok(r.status_code==400,"autosave rejects invalid answer options")
    r=client.post(f"/api/workflow/quizzes/{quiz_id}/attempts",json={"q1":"b"})
    ok(r.status_code==201 and r.json["score"]==100,"quiz auto-grading works")
    r=client.get(f"/api/workflow/courses/{course_id}/grades")
    ok(r.status_code==200 and len(r.json["grades"])>=2,"student gradebook shows results")
    ok(r.json["summary"]["earned"]==118 and r.json["summary"]["possible"]==120,"student weighted score correctly sums distinct grade items")
    client=qa_client(teacher_id)
    r=client.get(f"/api/workflow/courses/{course_id}/gradebook")
    ok(r.status_code==200 and len(r.json["students"])==1,"assigned instructor sees course roster gradebook")
    ok(r.json["students"][0]["earned"]==118 and r.json["students"][0]["possible"]==120,"instructor roster totals match student gradebook")
    r=client.get(f"/api/workflow/courses/{course_id}/grades?student_id={student_id}")
    ok(r.status_code==200 and r.json["summary"]["graded_items"]==2,"instructor can inspect one enrolled learner grade report")
    r=client.get(f"/api/workflow/courses/{course_id}/gradebook?student_id={student_id}")
    ok(r.status_code==200 and len(r.json["students"])==1,"course report remains limited to roster")
    r=client.get(f"/api/workflow/courses/{course_id+999999}/gradebook")
    ok(r.status_code==404,"instructor cannot access an unassigned course")
    client=qa_client(student_id)
    r=client.get("/api/notifications")
    ok(r.status_code==200 and len(r.json)>=2,"student notifications created")
    client=qa_client(admin_id)
    r=client.get("/api/school-admin/analytics")
    ok(r.status_code==200 and r.json["summary"]["assignments"]>=1,"school analytics work")
    r=client.get("/api/school-admin/audit-logs")
    ok(r.status_code==200 and len(r.json)>=2,"audit events are recorded")
    print("ALL ACADEMIC WORKFLOW INTEGRATION TESTS PASSED")
finally:
    if course_id:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM courses WHERE id=%s AND school_id=%s",(course_id,school_id))
                cur.execute("DELETE FROM users WHERE id IN (%s,%s)",(teacher_id,student_id))
        print("QA records cleaned up.")





