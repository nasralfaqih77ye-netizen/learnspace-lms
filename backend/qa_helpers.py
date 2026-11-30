from app import app

def qa_client(user_id):
    client = app.test_client()
    csrf_token = None
    def attach_token():
        nonlocal csrf_token
        with client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess.permanent = True
        response = client.get("/api/csrf-token")
        csrf_token = response.get_json()["csrf_token"]
    attach_token()
    original_open = client.open
    def open_with_csrf(*args, **kwargs):
        method = (kwargs.get("method") or "GET").upper()
        headers = dict(kwargs.get("headers") or {})
        if method in {"POST", "PUT", "PATCH", "DELETE"}:
            headers.setdefault("X-CSRF-Token", csrf_token)
            kwargs["headers"] = headers
        return original_open(*args, **kwargs)
    client.open = open_with_csrf
    return client
