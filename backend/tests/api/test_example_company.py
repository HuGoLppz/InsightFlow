"""La empresa de ejemplo (mejora 21, D92)."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select

from app.models import BatchStatus, Company, ImportBatch, ImportProfile, Role, SalesLine

pytestmark = pytest.mark.db

NOT_HERE = "Es una empresa de ejemplo: crea la tuya para importar tus ventas"


def create(client):
    response = client.post("/companies/example")
    assert response.status_code == 201, response.text
    return response.json()


def count(db, model, company_id):
    return db.scalar(select(func.count()).select_from(model).where(model.company_id == company_id))


def test_it_creates_a_marked_company_with_a_confirmed_load(client, db, dev_user):
    company = create(client)

    assert (company["name"], company["is_example"], company["role"]) == (
        "Tienda de ejemplo", True, "owner")
    [batch] = db.scalars(select(ImportBatch).where(ImportBatch.company_id == company["id"])).all()
    assert batch.status is BatchStatus.CONFIRMED
    assert (batch.summary["rows_with_errors"], batch.summary["rows_with_warnings"]) == (0, 0)
    assert batch.summary["rows_imported"] == count(db, SalesLine, company["id"]) >= 4000
    listed = client.get("/companies").json()
    assert [(c["name"], c["is_example"]) for c in listed] == [("Tienda de ejemplo", True)]
    coverage = client.get(f"/companies/{company['id']}/indicators/coverage").json()
    today = datetime.now(ZoneInfo(company["timezone"])).date()
    assert coverage["last_day"] == (today - timedelta(days=1)).isoformat()


def test_there_is_only_one_per_owner(client, db, dev_user):
    first = create(client)

    assert create(client)["id"] == first["id"]
    assert count(db, ImportBatch, first["id"]) == 1


def test_a_company_the_user_creates_is_not_an_example(client, dev_user):
    assert client.post("/companies", json={"name": "Mía"}).json()["is_example"] is False


def test_nobody_can_import_create_profiles_or_keys_in_it(client, db, dev_user):
    company = create(client)
    base = f"/companies/{company['id']}"
    profile = db.scalar(select(ImportProfile).where(ImportProfile.company_id == company["id"]))
    batch = db.scalar(select(ImportBatch).where(ImportBatch.company_id == company["id"]))

    assert not {"import", "revert", "manage_profiles"} & set(company["permissions"])
    file = {"file": ("v.csv", b"a,b\n1,2\n", "text/csv")}
    for response in (
            client.post(f"{base}/imports", files=file, data={"profile_id": str(profile.id)}),
            client.post(f"{base}/imports/inspect", files=file),
            client.post(f"{base}/imports/{batch.id}/revert"),
            client.post(f"{base}/profiles", json={**profile.definition, "name": "Otro"}),
            client.post(f"{base}/api-keys", json={"name": "k", "profile_id": str(profile.id)})):
        assert response.status_code == 403, response.text
        assert response.json() == {"detail": NOT_HERE}


def test_every_analysis_has_something_to_show(client, dev_user):
    company = create(client)
    base = f"/companies/{company['id']}"
    cover = client.get(f"{base}/indicators/coverage").json()
    period = {"date_from": cover["first_day"], "date_to": cover["last_day"]}
    money = {"currency": "EUR", **period}

    def get(path, **params):
        response = client.get(f"{base}{path}", params=params)
        assert response.status_code == 200, response.text
        return response.json()

    [margin] = get("/indicators", **period)["margins"]
    assert margin["current"]["available"] and margin["current"]["margin"]
    stores = get("/origins", dimension="store", **period)["by_currency"][0]["origins"]
    assert len(stores) == 3
    assert len(get("/origins/values")["dimensions"]) == 6
    times = get("/sales-times", **period)["by_currency"][0]
    assert times["has_hours"]
    groups = get("/products/groups", **money)["groups"]
    assert [g["group"] for g in groups] == ["a", "b", "c"]
    assert groups[0]["products_pct"] and float(groups[0]["products_pct"]) < 50
    stopping = get("/products/stopping", currency="EUR")
    # Los tres que se paran a propósito. Según el día en que se cree, alguno que se vende poco
    # lleva también un mes sin venderse.
    assert {"TEM-01", "TEM-02", "TEM-03"} <= {item["product_ref"] for item in stopping["items"]}
    assert stopping["total"] <= 6
    for product, companion in (("CAF-01", "ACC-01"), ("TE-01", "MEN-01")):
        together = get("/products/together", product=product, **money)
        assert companion in [item["product_ref"] for item in together["items"]]
    spend = {s["months"]: s for s in get("/cohorts/spend", currency="EUR")["summary"]}
    assert spend[3]["average"] and spend[6]["average"]
    assert get("/customers/lapsing", currency="EUR")["total"] >= 10
    segments = get("/segments", **money)
    assert segments["available"] and len(segments["groups"]) == 4
    [returns] = get("/returns", **period)["by_currency"]
    assert float(returns["returned"]) > 0 and float(returns["cancelled"]) > 0
    assert float(returns["discounts"] or 0) >= 0 and float(returns["price_discounts"]) > 0
    countries = get("/countries", **period)["by_currency"][0]["countries"]
    assert len(countries) >= 3
    assert get("/regions", **period)["by_currency"][0]["regions"]


def test_the_owner_deletes_it_at_once_without_a_password(client, db, dev_user, storage):
    company = create(client)

    response = client.delete(f"/companies/{company['id']}/example")

    assert response.status_code == 204, response.text
    assert client.get("/companies").json() == []
    assert client.get("/company-deletions").json() == []
    assert db.scalar(select(func.count()).select_from(Company)
                     .where(Company.id == company["id"])) == 0
    assert not list(storage.glob(f"{company['id']}/**/*.*"))
    assert create(client)["id"] != company["id"]


def test_a_normal_company_is_never_deleted_this_way(client, db, dev_user, make_company, join,
                                                    make_batch, make_line):
    company = make_company("Real")
    join(dev_user, company, Role.OWNER)
    make_line(make_batch(company))
    db.commit()

    response = client.delete(f"/companies/{company.id}/example")

    assert response.status_code == 409, response.text
    db.expire_all()
    assert db.get(Company, company.id).delete_after is None
    assert count(db, SalesLine, company.id) == 1


def test_nobody_deletes_someone_elses_company_this_way(client, db, dev_user, make_company,
                                                      make_user, join):
    company = make_company("Ajena")
    company.is_example = True       # Ni siquiera siendo de ejemplo.
    join(make_user("otra@example.com"), company, Role.OWNER)
    db.commit()

    assert client.delete(f"/companies/{company.id}/example").status_code == 404
    db.expire_all()
    assert db.get(Company, company.id).delete_after is None


def test_only_an_owner_of_the_example_deletes_it(client, db, dev_user, make_company, join):
    company = make_company("Tienda de ejemplo")
    company.is_example = True
    join(dev_user, company, Role.ADMIN)
    db.commit()

    assert client.delete(f"/companies/{company.id}/example").status_code == 403


def test_after_the_trial_it_cannot_be_created(client, db, dev_user):
    dev_user.trial_ends_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.commit()

    assert client.post("/companies/example").status_code == 403
    assert client.get("/companies").json() == []


def test_it_inherits_the_trial(client, db, dev_user):
    dev_user.trial_ends_at = datetime.now(timezone.utc) + timedelta(days=5)
    db.commit()

    assert create(client)["trial"]["days_left"] == 5


def test_if_the_import_fails_no_half_made_company_is_left(client, db, dev_user, monkeypatch):
    from app.services import example_company

    monkeypatch.setattr(example_company.example_data, "build_csv", lambda end: "sin,columnas\n")

    with pytest.raises(RuntimeError):
        client.post("/companies/example")

    assert db.scalar(select(func.count()).select_from(Company)) == 0


def test_there_is_a_limit_per_user(client, dev_user):
    codes = [client.post("/companies/example").status_code for _ in range(11)]

    assert codes == [201] * 10 + [429]
