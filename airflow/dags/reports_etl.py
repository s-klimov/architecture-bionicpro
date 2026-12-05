from datetime import datetime
import base64
import os
import urllib.request

from airflow import DAG
from airflow.operators.python import PythonOperator

CH_URL = os.environ.get("CLICKHOUSE_URL", "http://clickhouse:8123")
CH_USER = os.environ.get("CLICKHOUSE_USER", "default")
CH_PASSWORD = os.environ.get("CLICKHOUSE_PASSWORD", "clickhouse")
DATA_DIR = os.environ.get("DATA_DIR", "/opt/airflow/data")


def ch(sql):
    token = base64.b64encode(f"{CH_USER}:{CH_PASSWORD}".encode()).decode()
    request = urllib.request.Request(
        CH_URL,
        data=sql.encode(),
        headers={"Authorization": "Basic " + token},
        method="POST",
    )
    with urllib.request.urlopen(request) as response:
        response.read()


def load_csv(table, filename):
    ch(f"TRUNCATE TABLE {table}")
    with open(os.path.join(DATA_DIR, filename), encoding="utf-8") as source:
        body = source.read()
    ch(f"INSERT INTO {table} FORMAT CSVWithNames\n{body}")


def extract_crm():
    load_csv("crm_clients", "crm.csv")


def extract_telemetry():
    load_csv("telemetry", "telemetry.csv")


def build_mart():
    ch("TRUNCATE TABLE user_reports")
    ch(
        """
        INSERT INTO user_reports
        SELECT
            c.username,
            t.event_date,
            any(c.full_name),
            toUInt32(sum(t.movements)),
            toFloat32(avg(t.avg_signal))
        FROM telemetry AS t
        INNER JOIN crm_clients AS c ON t.prosthesis_id = c.prosthesis_id
        GROUP BY c.username, t.event_date
        """
    )
    ch("TRUNCATE TABLE etl_status")
    ch("INSERT INTO etl_status SELECT max(report_date) FROM user_reports")


with DAG(
    dag_id="reports_etl",
    start_date=datetime(2024, 1, 1),
    schedule="@daily",
    catchup=False,
) as dag:
    crm_task = PythonOperator(task_id="extract_crm", python_callable=extract_crm)
    telemetry_task = PythonOperator(task_id="extract_telemetry", python_callable=extract_telemetry)
    mart_task = PythonOperator(task_id="build_mart", python_callable=build_mart)
    [crm_task, telemetry_task] >> mart_task
