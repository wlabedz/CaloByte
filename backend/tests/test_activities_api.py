import uuid

import pytest

from calobyte.activities.models import ActivityType


def activity_body(**overrides):
    return {
        "activity_type": "running",
        "duration_min": 30,
        "kcal": 219,
        "performed_at": "2026-12-13T18:00:00+01:00",
        **overrides,
    }


def test_create_activity(client, auth, auth_user):
    r = client.post("/activities", headers=auth, json=activity_body())
    assert r.status_code == 201
    activity = r.json()
    assert activity["user_id"] == str(auth_user.id)
    assert activity["activity_type"] == "running"
    assert activity["duration_min"] == 30
    assert activity["kcal"] == 219


@pytest.mark.parametrize("bad", [
    {"activity_type": "chess"},
    {"duration_min": 0},
    {"duration_min": 1441},
    {"kcal": 0},
    {"kcal": 10001},
    {"performed_at": "2026-12-13T18:00:00"},
    {"performed_at": "9999-12-31T23:59:59-12:00"},
])
def test_create_activity_validation(client, auth, bad):
    assert client.post("/activities", headers=auth, json=activity_body(**bad)).status_code == 422
    assert client.get("/activities", headers=auth).json() == []


def test_list_activities_only_own_and_by_range(client, auth, make_user, headers_for):
    for kcal, performed_at in [(200, "2026-12-13T07:00:00+01:00"), (100, "2026-12-12T20:00:00+01:00")]:
        client.post("/activities", headers=auth, json=activity_body(kcal=kcal, performed_at=performed_at))
    other = headers_for(make_user("jan@example.com", "Jan"))
    client.post("/activities", headers=other, json=activity_body(kcal=999))

    assert [a["kcal"] for a in client.get("/activities", headers=auth).json()] == [100, 200]
    today = client.get(
        "/activities",
        headers=auth,
        params={"from": "2026-12-13T00:00:00+01:00", "to": "2026-12-14T00:00:00+01:00"},
    ).json()
    assert [a["kcal"] for a in today] == [200]
    assert client.get("/activities").status_code == 401


def test_delete_only_own_activity(client, auth, make_user, headers_for):
    activity_id = client.post("/activities", headers=auth, json=activity_body()).json()["id"]
    other = headers_for(make_user("jan@example.com", "Jan"))
    assert client.delete(f"/activities/{activity_id}", headers=other).status_code == 404
    assert len(client.get("/activities", headers=auth).json()) == 1

    assert client.delete(f"/activities/{activity_id}", headers=auth).status_code == 204
    assert client.get("/activities", headers=auth).json() == []
    assert client.delete(f"/activities/{uuid.uuid4()}", headers=auth).status_code == 404


def test_rates_use_profile_weight_without_resting_energy(client, auth):
    r = client.get("/activities/rates", headers=auth)
    assert r.status_code == 200
    rates = {rate["activity_type"]: rate["kcal_per_min"] for rate in r.json()}
    assert set(rates) == {kind.value for kind in ActivityType}
    # 60 kg, running 8.3 MET: (8.3 - 1) * 60 / 60 = 7.3 kcal per minute.
    assert rates["running"] == 7.3
    assert client.get("/activities/rates").status_code == 401
