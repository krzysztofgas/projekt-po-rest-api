from copy import deepcopy
from itertools import count

import pytest

import main

CLIENT = {"Authorization": "Bearer client-demo"}
SERVICE = {"Authorization": "Bearer service-demo"}
BIKE = {
    "model": "City E2",
    "battery_percent": 90,
    "hourly_rate_grosz": 600,
    "station_id": 1,
}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setitem(main.app.config, "TESTING", True)
    monkeypatch.setattr(main, "bikes", deepcopy(main.bikes))
    monkeypatch.setattr(main, "bike_ids", count(max(main.bikes) + 1))
    monkeypatch.setattr(main, "rentals", {})
    monkeypatch.setattr(main, "reports", [])
    return main.app.test_client()


def test_bike_management(client):
    response = client.post("/bikes", headers=SERVICE, json=BIKE)
    assert response.status_code == 201
    bike = response.get_json()
    url = f"/bikes/{bike['id']}"
    assert bike in client.get("/bikes").get_json()
    assert client.get(url).get_json() == {**BIKE, "id": bike["id"]}

    price = {"hourly_rate_grosz": 750}
    assert client.patch(url, headers=SERVICE, json=price).status_code == 200
    assert client.get(url).get_json() == {**bike, **price}
    assert client.delete(url, headers=SERVICE).status_code == 204
    assert client.get(url).status_code == 404


def test_rental_and_return(client):
    stations = client.get("/stations").get_json()
    assert {station["id"] for station in stations} == {1, 2}
    bike = client.get("/bikes/1").get_json()
    assert bike in client.get("/stations/1/bikes").get_json()

    response = client.post("/rentals", headers=CLIENT, json={"bike_id": 1})
    assert response.status_code == 201
    rental = response.get_json()
    assert rental["start_station_id"] == 1
    assert rental["ended_at"] is None
    assert client.get("/stations/1/bikes").get_json() == []

    url = f"/rentals/{rental['id']}/end"
    response = client.post(url, headers=CLIENT, json={"station_id": 2})
    assert response.status_code == 200
    returned = response.get_json()
    assert returned["end_station_id"] == 2
    assert returned["ended_at"] is not None
    assert {**bike, "station_id": 2} in client.get("/stations/2/bikes").get_json()
    assert client.get("/users/1/rentals", headers=CLIENT).get_json() == [returned]
    assert client.post(url, headers=CLIENT, json={"station_id": 1}).status_code == 409


def test_rented_bike_is_unavailable(client):
    data = {"bike_id": 1}
    assert client.post("/rentals", headers=CLIENT, json=data).status_code == 201
    assert client.post("/rentals", headers=CLIENT, json=data).status_code == 409
    assert client.delete("/bikes/1", headers=SERVICE).status_code == 409


def test_report_issue(client):
    data = {"description": "Przebita opona"}
    response = client.post("/bikes/1/issues", headers=CLIENT, json=data)
    assert response.status_code == 201
    assert response.get_json() == {**data, "id": 1, "bike_id": 1, "user_id": 1}


@pytest.mark.parametrize("changes", [
    {"battery_percent": -1},
    {"battery_percent": 101},
    {"hourly_rate_grosz": 0},
    {"model": " "},
    {"station_id": True},
    {"extra": 1},
])
def test_invalid_bike(client, changes):
    response = client.post("/bikes", headers=SERVICE, json={**BIKE, **changes})
    assert response.status_code == 400
    assert response.get_json()["error"]


def test_permissions(client):
    assert client.delete("/bikes/1").status_code == 401
    assert client.delete("/bikes/1", headers=CLIENT).status_code == 403
    assert client.get("/users/2/rentals", headers=CLIENT).status_code == 403
    assert client.get("/bikes/1").status_code == 200
