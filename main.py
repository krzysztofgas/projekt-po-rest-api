from datetime import datetime, timezone
from itertools import count
from threading import Lock

from flask import Flask, abort, jsonify, request
from werkzeug.exceptions import HTTPException

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16_384

# Dane testowe
users = {
    "client-demo": {"id": 1, "role": "client"},
    "service-demo": {"id": 2, "role": "service"},
}
stations = {
    1: {"id": 1, "name": "Rynek"},
    2: {"id": 2, "name": "Dworzec"},
}
bikes = {
    1: {
        "id": 1,
        "model": "City E1",
        "battery_percent": 85,
        "hourly_rate_grosz": 500,
        "station_id": 1,
    }
}
rentals = {}
reports = []
bike_ids = count(2)
lock = Lock()


# Walidacja i błędy
@app.errorhandler(HTTPException)
def handle_error(error):
    response = error.get_response()
    response.data = app.json.dumps({"error": error.description})
    response.content_type = "application/json"
    return response


def require_user(role):
    auth = request.authorization
    user = users.get(auth.token) if auth and auth.type == "bearer" else None
    if not user:
        abort(401, "Wymagany poprawny token Bearer.")
    if user["role"] != role:
        abort(403, "Brak uprawnień.")
    return user["id"]


def body(*fields):
    data = request.get_json()
    if not isinstance(data, dict) or set(data) != set(fields):
        abort(400, "Oczekiwane pola: " + ", ".join(fields))
    for key, value in data.items():
        if key in ("model", "description"):
            if not isinstance(value, str) or not value.strip():
                abort(400, f"Pole {key} wymaga niepustego tekstu.")
            data[key] = value.strip()
        elif key == "battery_percent":
            if type(value) is not int or not 0 <= value <= 100:
                abort(400, "Poziom baterii musi być liczbą całkowitą od 0 do 100.")
        elif type(value) is not int or value <= 0:
            abort(400, f"Pole {key} wymaga dodatniej liczby całkowitej.")
    if "station_id" in data and data["station_id"] not in stations:
        abort(404, "Nie znaleziono stacji.")
    return data


def get_bike(bike_id):
    if bike_id not in bikes:
        abort(404, "Nie znaleziono roweru.")
    return bikes[bike_id]


# Flota
@app.get("/bikes")
def list_bikes():
    with lock:
        return jsonify(list(bikes.values()))


@app.get("/bikes/<int:bike_id>")
def bike_details(bike_id):
    with lock:
        return jsonify(get_bike(bike_id))


@app.post("/bikes")
def add_bike():
    require_user("service")
    data = body("model", "battery_percent", "hourly_rate_grosz", "station_id")
    with lock:
        bike_id = next(bike_ids)
        bikes[bike_id] = {"id": bike_id, **data}
        return jsonify(bikes[bike_id]), 201


@app.patch("/bikes/<int:bike_id>")
def update_rate(bike_id):
    require_user("service")
    data = body("hourly_rate_grosz")
    with lock:
        bike = get_bike(bike_id)
        bike.update(data)
        return jsonify(bike)


@app.delete("/bikes/<int:bike_id>")
def delete_bike(bike_id):
    require_user("service")
    with lock:
        if get_bike(bike_id)["station_id"] is None:
            abort(409, "Nie można usunąć wypożyczonego roweru.")
        del bikes[bike_id]
        return "", 204


# Stacje
@app.get("/stations")
def list_stations():
    return jsonify(list(stations.values()))


@app.get("/stations/<int:station_id>/bikes")
def station_bikes(station_id):
    if station_id not in stations:
        abort(404, "Nie znaleziono stacji.")
    with lock:
        return jsonify([b for b in bikes.values() if b["station_id"] == station_id])


# Wypożyczenia
@app.post("/rentals")
def start_rental():
    user_id = require_user("client")
    bike_id = body("bike_id")["bike_id"]
    with lock:
        bike = get_bike(bike_id)
        if bike["station_id"] is None:
            abort(409, "Rower jest już wypożyczony.")
        rental_id = len(rentals) + 1
        rentals[rental_id] = {
            "id": rental_id,
            "user_id": user_id,
            "bike_id": bike_id,
            "hourly_rate_grosz": bike["hourly_rate_grosz"],
            "start_station_id": bike["station_id"],
            "end_station_id": None,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "ended_at": None,
        }
        bike["station_id"] = None
        return jsonify(rentals[rental_id]), 201


@app.post("/rentals/<int:rental_id>/end")
def end_rental(rental_id):
    user_id = require_user("client")
    station_id = body("station_id")["station_id"]
    with lock:
        rental = rentals.get(rental_id)
        if not rental:
            abort(404, "Nie znaleziono wypożyczenia.")
        if rental["user_id"] != user_id:
            abort(403, "To wypożyczenie należy do innego użytkownika.")
        if rental["ended_at"] is not None:
            abort(409, "Wypożyczenie zostało już zakończone.")
        bikes[rental["bike_id"]]["station_id"] = station_id
        rental["end_station_id"] = station_id
        rental["ended_at"] = datetime.now(timezone.utc).isoformat()
        return jsonify(rental)


@app.get("/users/<int:user_id>/rentals")
def rental_history(user_id):
    if require_user("client") != user_id:
        abort(403, "Możesz przeglądać tylko własną historię.")
    with lock:
        return jsonify([r for r in rentals.values() if r["user_id"] == user_id])


# Usterki
@app.post("/bikes/<int:bike_id>/issues")
def report_issue(bike_id):
    user_id = require_user("client")
    description = body("description")["description"]
    with lock:
        get_bike(bike_id)
        report = {
            "id": len(reports) + 1,
            "bike_id": bike_id,
            "user_id": user_id,
            "description": description,
        }
        reports.append(report)
        return jsonify(report), 201


if __name__ == "__main__":
    app.run()
