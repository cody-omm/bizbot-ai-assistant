import db
from conftest import make_lead


def login(client, password="test-password"):
    return client.post("/admin/login", data={"password": password})


# ---- public pages ----------------------------------------------------
def test_health_check(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


def test_home_redirects_to_chat(client):
    assert client.get("/").status_code == 302


def test_lead_form_saves_a_lead(client, app_module):
    data = make_lead(course=app_module.COURSES[0])
    resp = client.post("/lead", data=data)
    assert resp.status_code == 302
    assert "/success/" in resp.headers["Location"]
    assert db.get_stats()["total"] == 1


def test_lead_form_rejects_bad_email(client, app_module):
    data = make_lead(course=app_module.COURSES[0], email="nope")
    resp = client.post("/lead", data=data)
    assert resp.status_code == 200          # form shown again with errors
    assert db.get_stats()["total"] == 0


def test_duplicate_lead_is_not_saved_twice(client, app_module):
    data = make_lead(course=app_module.COURSES[0])
    client.post("/lead", data=data)
    resp = client.post("/lead", data=data)
    assert resp.status_code == 200
    assert db.get_stats()["total"] == 1


# ---- chat API --------------------------------------------------------
def test_chat_rejects_empty_history(client):
    resp = client.post("/api/chat", json={"history": []})
    assert resp.status_code == 400


def test_chat_returns_reply(client):
    resp = client.post(
        "/api/chat", json={"history": [{"role": "user", "content": "Hello"}]}
    )
    assert resp.status_code == 200
    assert resp.get_json() == {"ok": True, "reply": "Test reply"}


def test_chat_is_rate_limited(client):
    body = {"history": [{"role": "user", "content": "Hi"}]}
    for _ in range(15):
        assert client.post("/api/chat", json=body).status_code == 200
    assert client.post("/api/chat", json=body).status_code == 429


# ---- admin protection ------------------------------------------------
def test_admin_requires_login(client):
    resp = client.get("/admin")
    assert resp.status_code == 302
    assert "/admin/login" in resp.headers["Location"]


def test_csv_export_requires_login(client):
    assert client.get("/admin/export.csv").status_code == 302


def test_wrong_password_is_rejected(client):
    resp = login(client, "wrong")
    assert resp.status_code == 200
    assert b"Wrong password" in resp.data


def test_correct_password_opens_dashboard(client):
    assert login(client).status_code == 302
    assert client.get("/admin").status_code == 200


def test_login_is_locked_after_five_failures(client):
    for _ in range(5):
        login(client, "wrong")
    resp = login(client)                    # even the correct password
    assert resp.status_code == 429


def test_status_change_is_saved(client):
    lead_id = db.add_lead(**make_lead())
    login(client)
    resp = client.post(f"/admin/leads/{lead_id}/status", data={"status": "Converted"})
    assert resp.status_code == 302
    assert db.get_lead(lead_id)["status"] == "Converted"


def test_invalid_status_is_ignored(client):
    lead_id = db.add_lead(**make_lead())
    login(client)
    client.post(f"/admin/leads/{lead_id}/status", data={"status": "Hacked"})
    assert db.get_lead(lead_id)["status"] == "New"


def test_csv_export_content(client):
    db.add_lead(**make_lead())
    login(client)
    resp = client.get("/admin/export.csv")
    assert resp.status_code == 200
    assert resp.mimetype == "text/csv"
    assert b"Asha Verma" in resp.data


def test_csv_blocks_formula_injection(app_module):
    assert app_module.csv_safe("=1+1") == "'=1+1"
    assert app_module.csv_safe("normal text") == "normal text"