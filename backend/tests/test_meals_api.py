import json
import uuid
from types import SimpleNamespace

import pytest

from calobyte.core import gemini
from calobyte.core.gemini import AIServiceError
from calobyte.meals import parser as meal_parser
from calobyte.nutrition import age_on, daily_targets


def meal_body(**overrides):
    body = {
        "name": "Kanapki",
        "meal_type": "breakfast",
        "eaten_at": "2026-11-28T08:15:00+01:00",
        "raw_prompt": "2 kanapki z serem",
        "items": [
            {"ingredient_name": "Chleb", "weight_g": 80, "kcal": 200, "protein": 7,
             "fat": 2.5, "carbs": 38.5, "fiber": 4.6},
            {"ingredient_name": "Ser", "weight_g": 30, "kcal": 105.5, "protein": 7.2,
             "fat": 8, "carbs": 0, "fiber": 0},
        ],
    }
    return {**body, **overrides}


def test_create_meal_sums_items(client, auth, auth_user):
    r = client.post("/meals", headers=auth, json=meal_body())
    assert r.status_code == 201
    meal = r.json()
    assert meal["user_id"] == str(auth_user.id)
    assert meal["total_kcal"] == 305.5
    assert meal["total_protein"] == 14.2
    assert meal["total_fiber"] == 4.6
    assert [i["ingredient_name"] for i in meal["items"]] == ["Chleb", "Ser"]
    assert all(i["meal_id"] == meal["id"] for i in meal["items"])


def test_create_meal_validation(client, auth):
    assert client.post("/meals", headers=auth, json=meal_body(items=[])).status_code == 422
    naive = meal_body(eaten_at="2026-11-28T08:15:00")
    assert client.post("/meals", headers=auth, json=naive).status_code == 422
    assert client.post("/meals", headers=auth, json=meal_body(meal_type="snack")).status_code == 422
    bad_item = meal_body()
    bad_item["items"][0]["weight_g"] = 0
    assert client.post("/meals", headers=auth, json=bad_item).status_code == 422
    assert client.post("/meals", json=meal_body()).status_code == 401


@pytest.mark.parametrize("item", [{"weight_g": 0.001}, {"kcal": 60000}])
def test_create_meal_rejects_values_the_database_cannot_store(client, auth, item):
    items = [{**i, **item} for i in meal_body()["items"]]
    assert client.post("/meals", headers=auth, json=meal_body(items=items)).status_code == 422


@pytest.mark.parametrize("eaten_at", ["0001-01-01T00:00:00+14:00", "9999-12-31T23:59:59-12:00"])
def test_create_meal_rejects_absurd_dates(client, auth, eaten_at):
    r = client.post("/meals", headers=auth, json=meal_body(eaten_at=eaten_at))
    assert r.status_code == 422
    assert client.get("/meals", headers=auth).json() == []


def test_create_query_count_does_not_grow(client, auth, count_queries):
    def create_queries(size):
        body = meal_body(items=meal_body()["items"][:1] * size)
        with count_queries() as queries:
            assert client.post("/meals", headers=auth, json=body).status_code == 201
        return len(queries)

    assert create_queries(1) == create_queries(6)


def test_list_meals_only_own_and_by_range(client, auth, make_user, headers_for):
    client.post("/meals", headers=auth, json=meal_body(name="Wczoraj", eaten_at="2026-11-27T20:00:00+01:00"))
    client.post("/meals", headers=auth, json=meal_body(name="Dziś", eaten_at="2026-11-28T08:00:00+01:00"))
    other = headers_for(make_user("jan@example.com", "Jan"))
    client.post("/meals", headers=other, json=meal_body(name="Jana"))

    names = [m["name"] for m in client.get("/meals", headers=auth).json()]
    assert names == ["Wczoraj", "Dziś"]
    today = client.get(
        "/meals",
        headers=auth,
        params={"from": "2026-11-28T00:00:00+01:00", "to": "2026-11-29T00:00:00+01:00"},
    ).json()
    assert [m["name"] for m in today] == ["Dziś"]
    assert client.get("/meals").status_code == 401


def test_get_and_delete_meal(client, auth, make_user, headers_for):
    meal_id = client.post("/meals", headers=auth, json=meal_body()).json()["id"]
    other = headers_for(make_user("jan@example.com", "Jan"))
    # Someone else's meal looks like a missing one.
    assert client.get(f"/meals/{meal_id}", headers=other).status_code == 404
    assert client.delete(f"/meals/{meal_id}", headers=other).status_code == 404

    assert client.get(f"/meals/{meal_id}", headers=auth).json()["name"] == "Kanapki"
    assert client.delete(f"/meals/{meal_id}", headers=auth).status_code == 204
    assert client.get(f"/meals/{meal_id}", headers=auth).status_code == 404
    assert client.delete(f"/meals/{uuid.uuid4()}", headers=auth).status_code == 404


def test_update_meal_replaces_fields_and_items(client, auth):
    meal = client.post("/meals", headers=auth, json=meal_body()).json()
    body = meal_body(
        name="Owsianka",
        meal_type="dinner",
        eaten_at="2026-11-28T19:30:00+01:00",
        raw_prompt=None,
        items=[
            {"ingredient_name": " Płatki owsiane ", "weight_g": 50, "kcal": 190, "protein": 6.5,
             "fat": 3.5, "carbs": 33, "fiber": 5},
        ],
    )

    r = client.put(f"/meals/{meal['id']}", headers=auth, json=body)

    assert r.status_code == 200
    updated = r.json()
    assert updated["id"] == meal["id"]
    assert updated["name"] == "Owsianka"
    assert updated["meal_type"] == "dinner"
    assert updated["raw_prompt"] is None
    assert updated["total_kcal"] == 190
    assert updated["total_fiber"] == 5
    assert [i["ingredient_name"] for i in updated["items"]] == ["Płatki owsiane"]
    assert client.get(f"/meals/{meal['id']}", headers=auth).json() == updated


def test_update_meal_only_own_and_existing(client, auth, make_user, headers_for):
    meal_id = client.post("/meals", headers=auth, json=meal_body()).json()["id"]
    other = headers_for(make_user("jan@example.com", "Jan"))

    assert client.put(f"/meals/{meal_id}", headers=other, json=meal_body(name="Cudzy")).status_code == 404
    assert client.put(f"/meals/{uuid.uuid4()}", headers=auth, json=meal_body()).status_code == 404
    assert client.put(f"/meals/{meal_id}", json=meal_body()).status_code == 401
    assert client.get(f"/meals/{meal_id}", headers=auth).json()["name"] == "Kanapki"


def test_update_meal_validation(client, auth):
    meal_id = client.post("/meals", headers=auth, json=meal_body()).json()["id"]

    assert client.put(f"/meals/{meal_id}", headers=auth, json=meal_body(items=[])).status_code == 422
    naive = meal_body(eaten_at="2026-11-28T08:15:00")
    assert client.put(f"/meals/{meal_id}", headers=auth, json=naive).status_code == 422
    assert client.get(f"/meals/{meal_id}", headers=auth).json()["total_kcal"] == 305.5


def test_update_query_count_does_not_grow(client, auth, db_session, count_queries):
    def update_queries(size):
        item = meal_body()["items"][0]
        meal_id = client.post("/meals", headers=auth, json=meal_body(items=[item] * size)).json()["id"]
        db_session.expunge_all()
        with count_queries() as queries:
            r = client.put(f"/meals/{meal_id}", headers=auth, json=meal_body(items=[item] * size))
            assert r.status_code == 200
        return len(queries)

    assert update_queries(1) == update_queries(6)


def test_parse_ai(client, auth, db_session, monkeypatch):
    answer = {
        "name": "Owsianka",
        "items": [{"ingredient_name": "Płatki owsiane", "weight_g": 60, "kcal": 225,
                   "protein": 7.9, "fat": 3.9, "carbs": 35.2, "fiber": 6.1}],
    }
    sent = {}

    def create(**params):
        assert not db_session.in_transaction()
        sent.update(params)
        return SimpleNamespace(output_text=json.dumps(answer))

    fake = SimpleNamespace(interactions=SimpleNamespace(create=create))
    monkeypatch.setattr(gemini, "get_client", lambda: fake)

    r = client.post("/meals/parse-ai", headers=auth, json={"description": "owsianka"})
    assert r.status_code == 200
    assert r.json() == answer
    assert sent["input"] == "owsianka"
    assert sent["response_format"]["mime_type"] == "application/json"
    assert client.post("/meals/parse-ai", json={"description": "x"}).status_code == 401


@pytest.mark.parametrize("output", ["nie json", json.dumps({"name": "X", "items": [
    {"ingredient_name": "Y", "weight_g": 0, "kcal": 1, "protein": 0, "fat": 0, "carbs": 0, "fiber": 0}
]})])
def test_parse_ai_rejects_bad_answer(client, auth, monkeypatch, output):
    fake = SimpleNamespace(interactions=SimpleNamespace(
        create=lambda **_: SimpleNamespace(output_text=output)))
    monkeypatch.setattr(gemini, "get_client", lambda: fake)
    assert client.post("/meals/parse-ai", headers=auth, json={"description": "x"}).status_code == 502


def test_parse_ai_service_down(client, auth, monkeypatch):
    def create(**_):
        raise RuntimeError("429")

    fake = SimpleNamespace(interactions=SimpleNamespace(create=create))
    monkeypatch.setattr(gemini, "get_client", lambda: fake)
    with pytest.raises(AIServiceError):
        meal_parser.parse_meal("x")
    assert client.post("/meals/parse-ai", headers=auth, json={"description": "x"}).status_code == 502


def test_targets_from_profile(client, auth, auth_user):
    r = client.get("/auth/me/targets", headers=auth)
    assert r.status_code == 200
    assert set(r.json()) == {"kcal", "protein", "fat", "carbs"}
    assert r.json()["kcal"] > 1200
    assert client.get("/auth/me/targets").status_code == 401


def test_daily_targets_formula():
    # Mifflin-St Jeor: 10*80 + 6.25*180 - 5*30 + 5 = 1780; ×1.55 = 2759.
    t = daily_targets(weight_kg=80, height_cm=180, age=30, sex="male", activity="moderate")
    assert t == {"kcal": 2759, "protein": 138, "fat": 92, "carbs": 345}


def test_age_on():
    from datetime import date

    assert age_on(date(2000, 11, 29), date(2026, 11, 28)) == 25
    assert age_on(date(2000, 11, 28), date(2026, 11, 28)) == 26
