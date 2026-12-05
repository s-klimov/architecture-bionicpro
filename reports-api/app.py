import base64
import json
import os
import re
import urllib.request

from flask import Flask, jsonify, request

app = Flask(__name__)

CLICKHOUSE_URL = os.environ.get("CLICKHOUSE_URL", "http://clickhouse:8123")
CLICKHOUSE_USER = os.environ.get("CLICKHOUSE_USER", "default")
CLICKHOUSE_PASSWORD = os.environ.get("CLICKHOUSE_PASSWORD", "clickhouse")
KEYCLOAK_URL = os.environ.get("KEYCLOAK_URL", "http://keycloak:8080")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
USER_RE = re.compile(r"^[a-zA-Z0-9_]+$")


@app.after_request
def add_cors(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    return response


def current_username(auth_header):
    userinfo_url = KEYCLOAK_URL + "/realms/reports-realm/protocol/openid-connect/userinfo"
    info_request = urllib.request.Request(
        userinfo_url,
        headers={
            "Authorization": auth_header,
            # Токен выдан на localhost, Keycloak сверяет этот адрес.
            "Host": "localhost:8080",
        },
    )
    try:
        with urllib.request.urlopen(info_request, timeout=5) as response:
            payload = json.loads(response.read().decode())
            return payload.get("preferred_username")
    except Exception:
        return None


def clickhouse_json(sql):
    token = base64.b64encode(f"{CLICKHOUSE_USER}:{CLICKHOUSE_PASSWORD}".encode()).decode()
    query = urllib.request.Request(
        CLICKHOUSE_URL,
        data=(sql.strip() + "\nFORMAT JSON").encode(),
        headers={"Authorization": "Basic " + token},
        method="POST",
    )
    with urllib.request.urlopen(query, timeout=5) as response:
        payload = json.loads(response.read().decode())
        return payload.get("data", [])


@app.route("/reports", methods=["OPTIONS"])
def reports_options():
    return "", 204


@app.route("/reports", methods=["GET"])
def reports():
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return jsonify({"error": "Нужна аутентификация"}), 401

    username = current_username(auth_header)
    if not username:
        return jsonify({"error": "Нужна аутентификация"}), 401

    requested_user = request.args.get("username", "")
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")

    if not USER_RE.match(requested_user) or not DATE_RE.match(date_from) or not DATE_RE.match(date_to):
        return jsonify({"error": "Нужны username и период date_from, date_to"}), 400

    if requested_user != username:
        return jsonify({"error": "Можно получить только свой отчёт"}), 403

    if date_from > date_to:
        return jsonify({"error": "Дата начала позже даты конца"}), 400

    status_rows = clickhouse_json(
        "SELECT toString(processed_until) AS processed_until FROM etl_status "
        "ORDER BY processed_until DESC LIMIT 1"
    )
    if not status_rows:
        return jsonify({
            "username": username,
            "message": "Airflow ещё не подготовил витрину. Отчёта за этот период нет.",
            "rows": [],
        })

    processed_until = status_rows[0]["processed_until"]
    if date_from > processed_until or date_to > processed_until:
        return jsonify({
            "username": username,
            "message": f"Этот период ещё не обработан Airflow. В OLAP есть данные до {processed_until}.",
            "rows": [],
        })

    rows = clickhouse_json(
        f"""
        SELECT
            toString(report_date) AS report_date,
            full_name,
            movements,
            avg_signal
        FROM user_reports
        WHERE username = '{requested_user}'
          AND report_date >= '{date_from}'
          AND report_date <= '{date_to}'
        ORDER BY report_date
        """
    )
    return jsonify({
        "username": username,
        "message": "Отчёт из витрины ClickHouse.",
        "rows": rows,
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
