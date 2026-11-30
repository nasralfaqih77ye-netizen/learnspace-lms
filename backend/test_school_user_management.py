from app import app, DB_CONFIG
from qa_helpers import qa_client
import psycopg

ADMIN_EMAIL = "ali3wq@gmail.com"
TEST_EMAIL = "school-user-management-test@learnspace.invalid"
TEST_PASSWORD = "Temporary-QA-Password-2026!"

with psycopg.connect(**DB_CONFIG) as conn:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM users WHERE email=%s AND role='school_admin' AND school_id=1 AND is_active=TRUE",
            (ADMIN_EMAIL,),
        )
        admin = cur.fetchone()
        assert admin, "Active school admin account was not found"

client = qa_client(admin[0])
with client.session_transaction() as session_data:
    session_data["user_id"] = admin[0]
    session_data["user_role"] = "school_admin"

try:
    listed = client.get("/api/school-admin/users")
    assert listed.status_code == 200, listed.get_json()
    print("LIST:", listed.status_code)

    created = client.post("/api/school-admin/users", json={
        "name": "Temporary QA User",
        "email": TEST_EMAIL,
        "password": TEST_PASSWORD,
        "role": "student",
    })
    assert created.status_code == 201, created.get_json()
    user_id = created.get_json()["user"]["id"]
    print("CREATE:", created.status_code)

    updated = client.put(f"/api/school-admin/users/{user_id}", json={
        "name": "Updated QA User",
        "email": TEST_EMAIL,
        "role": "instructor",
    })
    assert updated.status_code == 200, updated.get_json()
    print("UPDATE:", updated.status_code)

    disabled = client.patch(f"/api/school-admin/users/{user_id}/status", json={"is_active": False})
    assert disabled.status_code == 200, disabled.get_json()
    print("DEACTIVATE:", disabled.status_code)

    denied = client.post("/api/login", json={"email": TEST_EMAIL, "password": TEST_PASSWORD})
    assert denied.status_code == 403, denied.get_json()
    print("DISABLED LOGIN:", denied.status_code, "(expected 403)")

    enabled = client.patch(f"/api/school-admin/users/{user_id}/status", json={"is_active": True})
    assert enabled.status_code == 200, enabled.get_json()
    print("REACTIVATE:", enabled.status_code)

    print("ALL SCHOOL USER MANAGEMENT CHECKS PASSED")
finally:
    with psycopg.connect(**DB_CONFIG) as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM users WHERE email=%s", (TEST_EMAIL,))




