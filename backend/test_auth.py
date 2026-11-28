import uuid
from datetime import UTC, datetime, timedelta

from auth import hash_password, verify_password
from models import AuthSession, Product, User

NEW_USER = {
    "name": "Jan",
    "surname": "Kowalski",
    "email": "jan@example.com",
    "birth_date": "1995-05-05",
    "weight_kg": 80,
    "height_cm": 180,
    "activity": "moderate",
    "sex": "male",
    "password": "tajne-haslo",
}


def test_password_hash_roundtrip():
    stored = hash_password("tajne-haslo")
    assert "tajne-haslo" not in stored
    assert verify_password("tajne-haslo", stored)
    assert not verify_password("inne-haslo", stored)
    assert not verify_password("tajne-haslo", "zepsuty-hash")
    # Losowa sól: ten sam tekst daje inny skrót.
    assert hash_password("tajne-haslo") != stored


def test_register_logs_in_and_hides_password(client, db_session):
    r = client.post("/users", json=NEW_USER)
    assert r.status_code == 201
    body = r.json()
    assert "password" not in body["user"] and "password_hash" not in body["user"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {body['token']}"})
    assert me.json()["email"] == "jan@example.com"
    stored = db_session.get(User, uuid.UUID(body["user"]["id"])).password_hash
    assert verify_password("tajne-haslo", stored)


def test_register_requires_long_password(client, db_session):
    r = client.post("/users", json={**NEW_USER, "password": "krotkie"})
    assert r.status_code == 422
    assert client.post("/users", json={k: v for k, v in NEW_USER.items() if k != "password"}).status_code == 422


def test_register_duplicate_email(client, db_session):
    assert client.post("/users", json=NEW_USER).status_code == 201
    assert client.post("/users", json={**NEW_USER, "email": "JAN@example.com"}).status_code == 409


def test_login_with_password(client, db_session):
    client.post("/users", json=NEW_USER)
    r = client.post("/auth/login", json={"email": "Jan@Example.COM", "password": "tajne-haslo"})
    assert r.status_code == 200
    assert r.json()["user"]["email"] == "jan@example.com"
    token = r.json()["token"]
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_login_wrong_password_or_email(client, db_session):
    client.post("/users", json=NEW_USER)
    wrong = client.post("/auth/login", json={"email": "jan@example.com", "password": "zle-haslo"})
    unknown = client.post("/auth/login", json={"email": "nikt@example.com", "password": "x"})
    assert wrong.status_code == unknown.status_code == 401
    # Ten sam komunikat: z odpowiedzi nie da się wyczytać, czy konto istnieje.
    assert wrong.json()["detail"] == unknown.json()["detail"] == "Nieprawidłowy e-mail lub hasło."
    assert client.post("/auth/login", json={"email": "bez-domeny", "password": "x"}).status_code == 422


def test_first_login_sets_password_for_old_account(client, make_user, db_session):
    user = make_user()
    assert user.password_hash is None
    first = client.post("/auth/login", json={"email": user.email, "password": "nowe-haslo"})
    assert first.status_code == 200
    db_session.refresh(user)
    assert verify_password("nowe-haslo", user.password_hash)
    again = client.post("/auth/login", json={"email": user.email, "password": "inne-haslo"})
    assert again.status_code == 401


def test_me_and_bad_tokens(client, auth, auth_user):
    r = client.get("/auth/me", headers=auth)
    assert r.status_code == 200
    assert r.json()["id"] == str(auth_user.id)
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer nieznany"}).status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Basic abc"}).status_code == 401
    # Stary nagłówek z id nie loguje.
    assert client.get("/auth/me", headers={"X-User-Id": str(auth_user.id)}).status_code == 401


def test_expired_session(client, auth, db_session):
    session = db_session.query(AuthSession).one()
    session.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()
    assert client.get("/auth/me", headers=auth).status_code == 401


def test_logout_ends_session(client, auth):
    assert client.post("/auth/logout", headers=auth).status_code == 204
    assert client.get("/auth/me", headers=auth).status_code == 401


def test_users_list_is_not_public(client, auth):
    assert client.get("/users").status_code == 405


def test_product_gets_owner(client, auth, auth_user, db_session):
    body = {"name": "Twaróg", "kcal": 100, "protein": 18, "fat": 1, "carbs": 3, "fiber": 0}
    r = client.post("/products", headers=auth, json=body)
    assert r.status_code == 201
    assert db_session.get(Product, uuid.UUID(r.json()["id"])).user_id == auth_user.id
