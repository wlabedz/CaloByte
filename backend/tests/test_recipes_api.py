import uuid
from decimal import Decimal

from calobyte.catalog.models import (
    Product,
    ProductSource,
    Recipe,
    RecipeItem,
    RecipeSource,
)
from calobyte.nutrition import Macros, recipe_per_serving


def make_product(db, name, **kw):
    vals = {"kcal": Decimal(250), "protein": Decimal(10), "fat": Decimal(5),
            "carbs": Decimal(40), "fiber": Decimal(3)}
    vals.update(kw)
    p = Product(name=name, source=ProductSource.user, **vals)
    db.add(p)
    db.commit()
    return p


def make_seed_recipe(db, name, category=None, source=RecipeSource.kaggle, **kw):
    vals = {"servings": 2, "ingredients_text": ["a", "b"], "directions": "d",
            "kcal": 100, "protein": 1, "fat": 1, "carbs": 1, "fiber": 1}
    vals.update(kw)
    r = Recipe(name=name, source=source, external_id=f"k-{uuid.uuid4()}", category=category,
               **vals)
    db.add(r)
    db.commit()
    return r


def two_items(db):
    bread = make_product(db, "chleb")
    butter = make_product(db, "masło", kcal=Decimal(717), protein=Decimal(1),
                          fat=Decimal(81), carbs=Decimal(1), fiber=Decimal(0))
    return bread, butter, [
        {"product_id": str(bread.id), "weight_g": 150},
        {"product_id": str(butter.id), "weight_g": 10},
    ]


def body(items, **kw):
    return {"name": "Kanapka", "servings": 2, "directions": "Smaruj.", "items": items, **kw}


def test_list_filters(client, db_session):
    make_seed_recipe(db_session, "Szarlotka", category="Ciasta")
    make_seed_recipe(db_session, "Sernik", category="Ciasta")
    make_seed_recipe(db_session, "Zupa", category="Zupy", source=RecipeSource.user)
    r = client.get("/recipes", params={"q": "SER"}).json()
    assert [x["name"] for x in r["items"]] == ["Sernik"]
    assert r["total"] == 1
    assert client.get("/recipes", params={"category": "Ciasta"}).json()["total"] == 2
    assert client.get("/recipes", params={"source": "user"}).json()["total"] == 1


def test_pagination(client, db_session):
    for n in ("A", "B", "C"):
        make_seed_recipe(db_session, n)
    r = client.get("/recipes", params={"page": 2, "limit": 1}).json()
    assert [x["name"] for x in r["items"]] == ["B"]
    assert (r["total"], r["page"], r["limit"]) == (3, 2, 1)
    assert client.get("/recipes", params={"limit": 101}).status_code == 422
    assert client.get("/recipes", params={"page": 0}).status_code == 422


def test_categories(client, db_session):
    make_seed_recipe(db_session, "A", category="Zupy i gulasze")
    make_seed_recipe(db_session, "B", category="Śniadania")
    make_seed_recipe(db_session, "C", category="Śniadania")
    make_seed_recipe(db_session, "D")
    make_seed_recipe(db_session, "E", category="Moja kategoria", source=RecipeSource.user)
    make_seed_recipe(db_session, "F", category="Napoje")
    r = client.get("/recipes/categories")
    assert r.status_code == 200
    assert r.json() == [
        {"category": "Śniadania", "count": 2},
        {"category": "Zupy i gulasze", "count": 1},
        {"category": "Napoje", "count": 1},
    ]


def names(client, **params):
    r = client.get("/recipes", params=params)
    assert r.status_code == 200
    return [x["name"] for x in r.json()["items"]]


def test_q_matches_ingredient_line(client, db_session):
    make_seed_recipe(db_session, "Gulasz", ingredients_text=["500 g Pierś z kurczaka", "sól"])
    make_seed_recipe(db_session, "Sałatka", ingredients_text=["sałata"])
    assert names(client, q="kurczak") == ["Gulasz"]
    assert names(client, q="PIERŚ Z") == ["Gulasz"]


def test_q_is_case_insensitive_for_polish_letters(client, db_session):
    make_seed_recipe(db_session, "Żurek", ingredients_text=["Śmietana"])
    assert names(client, q="żUREK") == ["Żurek"]
    assert names(client, q="śmietana") == ["Żurek"]
    assert names(client, q="ŚMIETANA") == ["Żurek"]


def test_q_does_not_match_across_ingredients(client, db_session):
    make_seed_recipe(db_session, "Zupa", ingredients_text=["mąka", "cukier"])
    assert names(client, q="mąka cukier") == []
    assert names(client, q="ka c") == []


def test_q_takes_wildcards_literally(client, db_session):
    make_seed_recipe(db_session, "Sok", ingredients_text=["100% soku"])
    make_seed_recipe(db_session, "Inny", ingredients_text=["1000 g wody"])
    make_seed_recipe(db_session, "Pod_kreska", ingredients_text=["x"])
    make_seed_recipe(db_session, "Podakreska", ingredients_text=["x"])
    assert names(client, q="100%") == ["Sok"]
    assert names(client, q="od_k") == ["Pod_kreska"]


def test_blank_q_is_ignored(client, db_session):
    make_seed_recipe(db_session, "A")
    make_seed_recipe(db_session, "B", category="Desery")
    assert names(client, q="   ") == ["A"]
    assert names(client, q="") == ["A"]


def test_numeric_filters_are_inclusive(client, db_session):
    make_seed_recipe(db_session, "Nisko", kcal=299, protein=24, total_min=30)
    make_seed_recipe(db_session, "Równo", kcal=300, protein=25, total_min=31)
    make_seed_recipe(db_session, "Wysoko", kcal=301, protein=26, total_min=29)
    make_seed_recipe(db_session, "BezCzasu", kcal=300, protein=25)
    assert names(client, max_kcal=300) == ["BezCzasu", "Nisko", "Równo"]
    assert names(client, min_protein=25) == ["BezCzasu", "Równo", "Wysoko"]
    assert names(client, max_total_min=30) == ["Nisko", "Wysoko"]
    assert names(client, max_kcal=0) == []


def test_numeric_filters_validate(client, db_session):
    assert client.get("/recipes", params={"max_kcal": -1}).status_code == 422
    assert client.get("/recipes", params={"min_protein": -1}).status_code == 422
    assert client.get("/recipes", params={"max_total_min": 0}).status_code == 422
    assert client.get("/recipes", params={"meal_type": "brunch"}).status_code == 422


def test_sweet_categories_hidden_by_default(client, db_session, auth, auth_user):
    make_seed_recipe(db_session, "Obiad", category="Dania główne")
    make_seed_recipe(db_session, "BezKategorii")
    make_seed_recipe(db_session, "Sernik", category="Desery", meal_types=["lunch"],
                     kcal=100, protein=30, total_min=5)
    make_seed_recipe(db_session, "Cola", category="Napoje")
    mine = make_seed_recipe(db_session, "Mój deser", category="Desery", source=RecipeSource.user)
    mine.user_id = auth_user.id
    db_session.commit()
    assert names(client) == ["BezKategorii", "Obiad"]
    assert names(client, meal_type="lunch") == []
    assert names(client, max_kcal=500, min_protein=1, max_total_min=10) == []
    assert names(client, q="sernik") == ["Sernik"]
    assert names(client, category="Napoje") == ["Cola"]
    assert names(client, source="user") == ["Mój deser"]
    r = client.get("/recipes", headers=auth, params={"mine": True})
    assert [x["name"] for x in r.json()["items"]] == ["Mój deser"]
    assert client.get("/recipes").json()["total"] == 2


def test_meal_type_filter(client, db_session):
    make_seed_recipe(db_session, "Lunch", meal_types=["lunch", "dinner"])
    make_seed_recipe(db_session, "Śniadanie", meal_types=["breakfast"])
    make_seed_recipe(db_session, "BezPory")
    make_seed_recipe(db_session, "UserBezPory", source=RecipeSource.user)
    make_seed_recipe(db_session, "UserKolacja", source=RecipeSource.user, meal_types=["dinner"])
    assert names(client, meal_type="lunch") == ["Lunch", "UserBezPory"]
    assert names(client, meal_type="dinner") == ["Lunch", "UserBezPory", "UserKolacja"]
    assert names(client, meal_type="breakfast") == ["Śniadanie", "UserBezPory"]


def test_filters_combine_and_total_matches(client, db_session):
    make_seed_recipe(db_session, "Pasuje", category="Dania główne", meal_types=["lunch"],
                     kcal=400, protein=30, total_min=20, ingredients_text=["kurczak"])
    make_seed_recipe(db_session, "ZaTłusty", category="Dania główne", meal_types=["lunch"],
                     kcal=900, protein=30, total_min=20, ingredients_text=["kurczak"])
    make_seed_recipe(db_session, "ZaMałoBiałka", category="Dania główne", meal_types=["lunch"],
                     kcal=400, protein=5, total_min=20, ingredients_text=["kurczak"])
    make_seed_recipe(db_session, "InnaPora", category="Dania główne", meal_types=["dinner"],
                     kcal=400, protein=30, total_min=20, ingredients_text=["kurczak"])
    make_seed_recipe(db_session, "Wolne", category="Dania główne", meal_types=["lunch"],
                     kcal=400, protein=30, total_min=90, ingredients_text=["kurczak"])
    params = {"q": "kurczak", "category": "Dania główne", "meal_type": "lunch",
              "max_kcal": 500, "min_protein": 25, "max_total_min": 30}
    r = client.get("/recipes", params={**params, "limit": 1}).json()
    assert [x["name"] for x in r["items"]] == ["Pasuje"]
    assert r["total"] == 1
    r = client.get("/recipes", params={"max_kcal": 500, "limit": 1, "page": 2}).json()
    assert r["total"] == 4
    assert len(r["items"]) == 1


def test_order_by_rating_then_name(client, db_session):
    make_seed_recipe(db_session, "Dobry", rating=Decimal("4.2"))
    make_seed_recipe(db_session, "Najlepszy", rating=Decimal("4.8"))
    make_seed_recipe(db_session, "Bez oceny")
    make_seed_recipe(db_session, "Aaa bez oceny")
    make_seed_recipe(db_session, "Zzz 4.5", rating=Decimal("4.5"))
    assert names(client) == ["Najlepszy", "Aaa bez oceny", "Bez oceny", "Zzz 4.5", "Dobry"]


def test_order_paging_is_stable(client, db_session):
    for _ in range(5):
        make_seed_recipe(db_session, "Takie same")
    seen = []
    for page in (1, 2, 3):
        r = client.get("/recipes", params={"page": page, "limit": 2}).json()
        seen += [x["id"] for x in r["items"]]
    assert len(set(seen)) == 5


def test_list_query_count_is_constant(client, db_session, count_queries):
    def count(size):
        for n in range(size):
            make_seed_recipe(db_session, f"R{size}-{n}")
        with count_queries() as queries:
            r = client.get("/recipes", params={"q": "r", "meal_type": "lunch", "max_kcal": 999})
        assert r.status_code == 200
        return len(queries)

    assert count(1) == count(8)


def test_detail_kaggle_and_404(client, db_session):
    rec = make_seed_recipe(db_session, "Sernik", source_url="http://x", rating=Decimal("4.5"))
    d = client.get(f"/recipes/{rec.id}").json()
    assert d["items"] == []
    assert d["source_url"] == "http://x"
    assert d["rating"] == 4.5
    r = client.get(f"/recipes/{uuid.uuid4()}")
    assert r.status_code == 404
    assert r.json()["detail"] == "Nie znaleziono przepisu."


def test_create_recipe(client, db_session, auth, auth_user):
    bread, butter, items = two_items(db_session)
    r = client.post("/recipes", headers=auth, json=body(items, prep_min=5, cook_min=10))
    assert r.status_code == 201
    d = r.json()
    expected = recipe_per_serving(
        [(Macros(bread.kcal, bread.protein, bread.fat, bread.carbs, bread.fiber), Decimal(150)),
         (Macros(butter.kcal, butter.protein, butter.fat, butter.carbs, butter.fiber), Decimal(10))], 2)
    assert isinstance(d["kcal"], (int, float))
    assert d["kcal"] == float(expected.kcal)
    assert d["protein"] == float(expected.protein)
    assert d["fat"] == float(expected.fat)
    assert d["ingredients_text"] == ["150 g chleb", "10 g masło"]
    assert d["source"] == "user"
    assert d["user_id"] == str(auth_user.id)
    assert d["total_min"] == 15
    assert [i["product_name"] for i in d["items"]] == ["chleb", "masło"]
    assert d["items"][0]["kcal"] == 375


def test_create_validation(client, db_session, auth):
    _, _, items = two_items(db_session)
    assert client.post("/recipes", headers=auth, json=body([])).status_code == 422
    bad = [{**items[0], "weight_g": 0}]
    assert client.post("/recipes", headers=auth, json=body(bad)).status_code == 422
    unknown = [items[0], {"product_id": str(uuid.uuid4()), "weight_g": 5}]
    r = client.post("/recipes", headers=auth, json=body(unknown))
    assert r.status_code == 422
    assert "2" in r.json()["detail"]


def test_create_rejects_values_the_database_cannot_store(client, db_session, auth):
    _, _, items = two_items(db_session)
    tiny = [{**items[0], "weight_g": 0.001}]
    assert client.post("/recipes", headers=auth, json=body(tiny)).status_code == 422
    huge = [{**items[1], "weight_g": 10000}] * 2
    assert client.post("/recipes", headers=auth, json=body(huge, servings=1)).status_code == 422


def test_detail_query_count_does_not_grow(client, db_session, auth, count_queries):
    def detail_queries(size):
        items = [
            {"product_id": str(make_product(db_session, f"p{size}-{n}").id), "weight_g": 10}
            for n in range(size)
        ]
        with count_queries() as created:
            rid = client.post("/recipes", headers=auth, json=body(items)).json()["id"]
        db_session.expire_all()
        with count_queries() as read:
            assert client.get(f"/recipes/{rid}").status_code == 200
        return len(created), len(read)

    assert detail_queries(1) == detail_queries(6)


def test_update_replaces_items(client, db_session, auth):
    _, _, items = two_items(db_session)
    rid = client.post("/recipes", headers=auth, json=body(items)).json()["id"]
    r = client.put(f"/recipes/{rid}", headers=auth, json=body([items[0]], servings=1, name="Chleb"))
    assert r.status_code == 200
    d = r.json()
    assert len(d["items"]) == 1
    assert d["kcal"] == 375
    assert d["name"] == "Chleb"
    assert d["ingredients_text"] == ["150 g chleb"]
    assert d["total_min"] is None
    assert db_session.query(RecipeItem).count() == 1


def test_seed_recipe_read_only(client, db_session, auth):
    rec = make_seed_recipe(db_session, "Sernik")
    _, _, items = two_items(db_session)
    r = client.put(f"/recipes/{rec.id}", headers=auth, json=body(items))
    assert r.status_code == 403
    assert r.json()["detail"] == "Przepisów z katalogu nie można zmieniać."
    assert client.delete(f"/recipes/{rec.id}", headers=auth).status_code == 403
    assert client.put(f"/recipes/{uuid.uuid4()}", headers=auth, json=body(items)).status_code == 404


def test_delete_recipe(client, db_session, auth):
    _, _, items = two_items(db_session)
    rid = client.post("/recipes", headers=auth, json=body(items)).json()["id"]
    assert client.delete(f"/recipes/{rid}", headers=auth).status_code == 204
    db_session.expire_all()
    assert db_session.query(RecipeItem).count() == 0
    assert client.get(f"/recipes/{rid}").status_code == 404


def test_recipe_requires_login(client, db_session):
    _, _, items = two_items(db_session)
    r = client.post("/recipes", json=body(items))
    assert r.status_code == 401
    bad = client.post("/recipes", json=body(items), headers={"Authorization": "Basic abc"})
    assert bad.status_code == 401
    unknown = client.post("/recipes", json=body(items), headers={"Authorization": "Bearer nieznany"})
    assert unknown.status_code == 401


def test_only_owner_can_change_recipe(client, db_session, auth, make_user, headers_for):
    _, _, items = two_items(db_session)
    rid = client.post("/recipes", headers=auth, json=body(items)).json()["id"]
    other = headers_for(make_user("jan@example.com", "Jan"))
    r = client.put(f"/recipes/{rid}", headers=other, json=body(items))
    assert r.status_code == 403
    assert r.json()["detail"] == "Możesz zmieniać tylko własne przepisy."
    assert client.delete(f"/recipes/{rid}", headers=other).status_code == 403
    # Other users' recipes can be viewed.
    assert client.get(f"/recipes/{rid}", headers=other).status_code == 200


def test_list_mine(client, db_session, auth, make_user, headers_for):
    make_seed_recipe(db_session, "Sernik")
    _, _, items = two_items(db_session)
    client.post("/recipes", headers=auth, json=body(items, name="Moja"))
    other = headers_for(make_user("jan@example.com", "Jan"))
    client.post("/recipes", headers=other, json=body(items, name="Jana"))
    mine = client.get("/recipes", headers=auth, params={"mine": True}).json()
    assert [x["name"] for x in mine["items"]] == ["Moja"]
    assert client.get("/recipes", params={"mine": True}).status_code == 401
    assert client.get("/recipes").json()["total"] == 3


def test_detail_of_user_recipe_derives_portion_weight(client, db_session, auth):
    _, _, items = two_items(db_session)
    rid = client.post("/recipes", headers=auth, json=body(items)).json()["id"]
    d = client.get(f"/recipes/{rid}").json()
    assert d["unit_weights"] == {"portion": 80}
    assert d["ingredients"][0] == {"amount": 150, "unit": "g", "name": "chleb"}
    assert (d["image_url"], d["meal_types"], d["macros_estimated"]) == (None, [], False)


def test_detail_of_catalogue_recipe_returns_stored_fields(client, db_session):
    rec = make_seed_recipe(
        db_session,
        "Rosół",
        unit_weights={"portion": 350, "ml": 1},
        image_url="https://img.example/rosol.jpg",
        meal_types=["lunch"],
        ingredients=[{"amount": 1.5, "unit": "l", "name": "woda"}],
        macros_estimated=True,
    )
    d = client.get(f"/recipes/{rec.id}").json()
    assert d["unit_weights"] == {"portion": 350, "ml": 1}
    assert d["image_url"] == "https://img.example/rosol.jpg"
    assert d["meal_types"] == ["lunch"]
    assert d["macros_estimated"] is True
    assert d["ingredients"] == [{"amount": 1.5, "unit": "l", "name": "woda"}]
    listed = client.get("/recipes").json()["items"][0]
    assert listed["image_url"] == "https://img.example/rosol.jpg"
    assert listed["meal_types"] == ["lunch"]
    assert listed["macros_estimated"] is True
