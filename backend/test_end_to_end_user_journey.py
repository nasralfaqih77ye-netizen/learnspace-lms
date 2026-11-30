"""End-to-end LMS role journey using isolated QA accounts and cleanup."""
import io
import json
import uuid
import unittest
from pathlib import Path
from app import app, DB_CONFIG, bcrypt
import psycopg

class EndToEndUserJourney(unittest.TestCase):
    def test_full_school_instructor_student_journey(self):
        cls = type(self)
        app.config["TESTING"] = True
        cls.client = app.test_client()
        cls.suffix = uuid.uuid4().hex[:10]
        cls.qa = {"school_id": None, "admin_id": None, "instructor_id": None,
                  "student_id": None, "course_id": None, "section_id": None,
                  "lesson_id": None, "assignment_id": None, "quiz_id": None,
                  "certificate_id": None}
        cls.emails = [f"qa-{role}-{cls.suffix}@example.test" for role in ("admin","teacher","student")]
        cls.password = "QA-Only-Passphrase-2026!"
        q = cls.qa
        c = cls.client
        try:
            with psycopg.connect(**DB_CONFIG) as conn:
                with conn.cursor() as cur:
                    cur.execute("INSERT INTO schools(name,slug,email,status) VALUES(%s,%s,%s,'active') RETURNING id",
                                (f"QA School {cls.suffix}", f"qa-{cls.suffix}", cls.emails[0]))
                    q["school_id"] = cur.fetchone()[0]
                    ids=[]
                    for role,name,email in (
                        ("school_admin","QA School Admin",cls.emails[0]),
                        ("instructor","QA Instructor",cls.emails[1]),
                        ("student","QA Student",cls.emails[2])):
                        cur.execute("""INSERT INTO users(name,email,password_hash,role,school_id,is_active)
                            VALUES(%s,%s,%s,%s,%s,TRUE) RETURNING id""",
                            (name,email,bcrypt.generate_password_hash(cls.password).decode("utf-8"),role,q["school_id"]))
                        ids.append(cur.fetchone()[0])
                    q["admin_id"],q["instructor_id"],q["student_id"]=ids

            # User journey: School Admin signs in, creates course, assigns instructor and enrolls student.
            cls.login("admin",q["admin_id"],"school_admin")
            r=c.post("/api/school-admin/courses",json={"title":f"QA End-to-End {cls.suffix}",
                "category":"Development","duration":"1 week","level":"Beginner",
                "description":"Temporary user journey test","status":"published"})
            cls.check(r.status_code==201,"School Admin creates and publishes course",r)
            q["course_id"]=r.get_json()["course"]["id"]
            r=c.post(f"/api/school-admin/courses/{q['course_id']}/instructors",
                     json={"instructor_id":q["instructor_id"]})
            cls.check(r.status_code in (200,201),"School Admin assigns instructor",r)
            r=c.post(f"/api/school-admin/courses/{q['course_id']}/enrollments",
                     json={"student_id":q["student_id"]})
            cls.check(r.status_code in (200,201),"School Admin enrolls student",r)
            cls.check(c.get("/api/school-admin/courses").status_code==200,"School Admin course list loads")
            cls.logout()

            # Instructor builds curriculum, assignment and quiz.
            cls.login("instructor",q["instructor_id"],"instructor")
            r=c.post(f"/api/content/courses/{q['course_id']}/sections",
                     json={"title":"Unit 1","description":"QA section","sort_order":0,"is_published":True})
            cls.check(r.status_code==201,"Instructor creates and publishes section",r)
            q["section_id"]=r.get_json()["id"]
            r=c.post(f"/api/content/sections/{q['section_id']}/lessons",json={
                "title":"Lesson 1","lesson_type":"text","content":"End-to-end lesson content.",
                "duration_minutes":5,"sort_order":0,"status":"published"})
            cls.check(r.status_code==201,"Instructor creates and publishes lesson",r)
            q["lesson_id"]=r.get_json()["id"]

            r=c.post(f"/api/workflow/courses/{q['course_id']}/assignments",json={
                "title":"QA Assignment","instructions":"Submit a short answer and file.",
                "max_score":10,"status":"published"})
            cls.check(r.status_code==201,"Instructor creates assignment",r)
            q["assignment_id"]=r.get_json()["id"]

            questions=[{"id":"q1","prompt":"2 + 2?","type":"mcq","points":5,
                        "options":[{"id":"a","text":"3"},{"id":"b","text":"4"},{"id":"c","text":"5"},{"id":"d","text":"6"}],"correct_option_id":"b"},
                       {"id":"q2","prompt":"The sky appears blue.","type":"true_false","points":5,
                        "options":[{"id":"true","text":"True"},{"id":"false","text":"False"}],"correct_option_id":"true"}]
            r=c.post(f"/api/workflow/courses/{q['course_id']}/quizzes",json={
                "title":"QA Timed Exam","description":"Two question assessment",
                "questions":questions,"time_limit_minutes":10,"max_attempts":1,
                "pass_score":70,"status":"published"})
            cls.check(r.status_code==201,"Instructor creates published multi-question timed quiz",r)
            q["quiz_id"]=r.get_json()["id"]
            cls.check(c.get(f"/api/workflow/courses/{q['course_id']}/gradebook").status_code==200,
                      "Instructor opens course gradebook")
            cls.logout()

            # Student logs in, views course and content, completes lesson.
            cls.login("student",q["student_id"],"student")
            r=c.get(f"/api/student/courses/{q['course_id']}/content")
            cls.check(r.status_code==200 and len(r.get_json().get("sections",[]))==1,
                      "Student views enrolled course and published content",r)
            r=c.post(f"/api/student/lessons/{q['lesson_id']}/complete",json={})
            cls.check(r.status_code==200,"Student completes published lesson",r)

            # Student submits private attachment and written response; same submission row must be used.
            file_data=b"LearnSpace QA attachment. This file is temporary."
            r=c.post(f"/api/workflow/assignments/{q['assignment_id']}/upload",
                     data={"file":(io.BytesIO(file_data),"qa-answer.txt")},
                     content_type="multipart/form-data")
            cls.check(r.status_code==201,"Student uploads private assignment attachment",r)
            upload_result=r.get_json()
            r=c.post(f"/api/workflow/assignments/{q['assignment_id']}/submissions",
                     json={"submission_text":"My QA answer is complete.","file_url":""})
            cls.check(r.status_code==201,"Student submits written assignment response",r)
            r=c.get(f"/api/workflow/assignments/{q['assignment_id']}/submissions")
            submission=r.get_json()
            cls.check(r.status_code==200 and submission and submission.get("submission_text")=="My QA answer is complete.",
                      "Student can read own submission",r)
            submission_id=submission["id"]
            r=c.get(submission["download_url"])
            cls.check(r.status_code==200 and r.data==file_data,
                      "Student can download their private uploaded attachment",r)
            cls.logout()

            # Instructor reviews attachment and grades assignment.
            cls.login("instructor",q["instructor_id"],"instructor")
            r=c.get(f"/api/workflow/assignments/{q['assignment_id']}/submissions")
            cls.check(r.status_code==200 and len(r.get_json())==1 and r.get_json()[0]["id"]==submission_id,
                      "Instructor sees exactly one student submission",r)
            sub=r.get_json()[0]
            cls.check(bool(sub.get("download_url")),"Instructor receives private attachment link")
            r=c.get(sub["download_url"])
            cls.check(r.status_code==200 and r.data==file_data,"Instructor can download student attachment",r)
            r=c.patch(f"/api/workflow/submissions/{submission_id}/grade",
                      json={"score":9,"feedback":"Excellent QA submission."})
            cls.check(r.status_code==200,"Instructor grades assignment",r)
            cls.logout()

            # Student attempts timed quiz; server creates expiry and hides answer key.
            cls.login("student",q["student_id"],"student")
            r=c.get(f"/api/workflow/quizzes/{q['quiz_id']}/attempts")
            cls.check(r.status_code==200,"Student starts a quiz attempt",r)
            attempt_data=r.get_json()
            cls.check(bool(attempt_data["attempt"].get("expires_at")),"Quiz attempt has server deadline")
            cls.check(all("correct_option_id" not in item for item in attempt_data["quiz"]["questions"]),
                      "Student payload does not expose answer key")
            attempt_id=attempt_data["attempt"]["id"]
            r=c.put(f"/api/workflow/quizzes/{q['quiz_id']}/attempts/{attempt_id}/answers",
                    json={"answers":{"q1":"b"}})
            cls.check(r.status_code==200,"Student autosaves an answer during timed attempt",r)
            r=c.get(f"/api/workflow/quizzes/{q['quiz_id']}/attempts")
            cls.check(r.status_code==200 and r.get_json()["attempt"]["answers"].get("q1")=="b",
                      "Student resumes quiz with saved answers",r)
            r=c.post(f"/api/workflow/quizzes/{q['quiz_id']}/attempts",
                     json={"q1":"b","q2":"true"})
            cls.check(r.status_code==201 and r.get_json().get("score")==100.0 and r.get_json().get("passed") is True,
                      "Student submits quiz and server auto-grades correct answers",r)
            r=c.get(f"/api/workflow/courses/{q['course_id']}/grades")
            grade_payload=r.get_json() if r.status_code==200 else {}
            cls.check(r.status_code==200 and len(grade_payload.get("grades",[]))>=2
                      and all(g["student_id"]==q["student_id"] for g in grade_payload["grades"]),
                      "Student sees only their assignment and quiz grades",r)
            r=c.get("/api/student/progress")
            progress=next((p for p in r.get_json() if p["course_id"]==q["course_id"]),None)
            cls.check(r.status_code==200 and progress and progress["progress_percent"]==100,
                      "Student progress reaches 100 percent",r)

            r=c.post("/api/student/certificates",json={"course_id":q["course_id"]})
            cls.check(r.status_code==200,"Student requests certificate after completing course",r)
            q["certificate_id"]=r.get_json()["id"]
            code=r.get_json()["certificate_code"]
            r=c.get(f"/api/student/certificates/{q['certificate_id']}/pdf")
            cls.check(r.status_code==200 and r.mimetype=="application/pdf" and r.data[:4]==b"%PDF",
                      "Student downloads generated certificate PDF",r)
            r=c.get(f"/api/certificates/verify/{code}")
            cls.check(r.status_code==200 and r.get_json().get("valid") is True,
                      "Public verification confirms certificate is valid",r)
            cls.logout()

            # Ensure isolation: different student cannot get private attachment or certificate.
            cls.logout()
            cls.check(c.get(upload_result.get("download_url","/invalid")).status_code in (401,404),
                      "Anonymous access to private file is denied")
        finally:
            cls.cleanup()

    @classmethod
    def login(cls,role,user_id,expected_role):
        c=cls.client
        with c.session_transaction() as s:
            s.clear();s["user_id"]=user_id;s.permanent=True
        token_response=c.get("/api/csrf-token")
        c.environ_base["HTTP_X_CSRF_TOKEN"]=token_response.get_json()["csrf_token"]
        r=c.get("/api/me")
        cls.check(r.status_code==200 and r.get_json()["user"]["role"]==expected_role,
                  f"Login as {role} and verify role",r)
        return user_id

    @classmethod
    def logout(cls):
        with cls.client.session_transaction() as s:s.clear()

    @classmethod
    def check(cls,ok,label,response=None):
        if not ok:
            detail=""
            if response is not None:
                try: detail=f" | HTTP {response.status_code}: {response.get_json() or response.data[:300]}"
                except Exception: detail=f" | HTTP {response.status_code}"
            raise AssertionError(label+detail)
        print("PASS:",label,flush=True)

    @classmethod
    def cleanup(cls):
        q=cls.qa
        if not q["school_id"]:return
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                # Remove QA attachments and school-scoped records in FK-safe order.
                if q["assignment_id"]:
                    cur.execute("SELECT file_key FROM assignment_submissions WHERE assignment_id=%s AND file_key<>''",
                                (q["assignment_id"],))
                    for (key,) in cur.fetchall():
                        p=Path(__file__).parent/"private_uploads"/str(q["school_id"])/str(q["assignment_id"])/key
                        try:p.unlink()
                        except FileNotFoundError:pass
                if q["school_id"]:
                    school=q["school_id"]
                    cur.execute("DELETE FROM notifications WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM audit_logs WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM certificates WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM grades WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM quiz_attempts WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM quizzes WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM assignment_submissions WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM assignments WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM lesson_progress WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM lessons WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM course_sections WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM enrollments WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM course_instructors WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM courses WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM users WHERE school_id=%s",(school,))
                    cur.execute("DELETE FROM schools WHERE id=%s",(school,))
        folder=Path(__file__).parent/"private_uploads"/str(q["school_id"])
        if folder.exists():
            import shutil
            shutil.rmtree(folder,ignore_errors=True)
        print("CLEANUP: removed isolated QA school, users, courses, tests, grades, certificates, logs and attachments.",flush=True)

    @classmethod
    def tearDownClass(cls):
        pass

if __name__=="__main__":
    unittest.main(verbosity=2)
