# API miejskiej wypożyczalni rowerów

Aplikacja Flask do zarządzania flotą, stacjami, wypożyczeniami i zgłoszeniami usterek. Dane są przechowywane w pamięci i resetują się po restarcie.

## Uruchomienie

W katalogu projektu wykonaj kolejno:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

Adres lokalny to `http://127.0.0.1:5000`. Żądania z danymi wymagają `Content-Type: application/json`.

## API

Do operacji chronionych dodaj nagłówek `Authorization: Bearer <token>`. Testowe tokeny to `client-demo` dla klienta o ID 1 i `service-demo` dla serwisu.

| Metoda i ścieżka           | Dostęp    | Operacja lub wymagane pola JSON                               |
| -------------------------- | --------- | ------------------------------------------------------------- |
| `GET /bikes`               | Publiczny | Lista rowerów                                                 |
| `GET /bikes/{id}`          | Publiczny | Szczegóły roweru                                              |
| `POST /bikes`              | Serwis    | `model`, `battery_percent`, `hourly_rate_grosz`, `station_id` |
| `PATCH /bikes/{id}`        | Serwis    | `hourly_rate_grosz`                                           |
| `DELETE /bikes/{id}`       | Serwis    | Usunięcie roweru                                              |
| `GET /stations`            | Publiczny | Lista stacji                                                  |
| `GET /stations/{id}/bikes` | Publiczny | Rowery na stacji                                              |
| `POST /rentals`            | Klient    | `bike_id`                                                     |
| `POST /rentals/{id}/end`   | Klient    | `station_id` stacji zwrotu                                    |
| `GET /users/{id}/rentals`  | Klient    | Własna historia wypożyczeń                                    |
| `POST /bikes/{id}/issues`  | Klient    | `description`                                                 |

Stawkę godzinową podawaj w pełnych groszach, a poziom baterii w procentach od 0 do 100.

## Testy

```bash
.venv/bin/python -m pytest -q
```

Testy korzystają z klienta testowego Flask. Każdy test ma osobny stan danych i działa bez uruchamiania serwera.
