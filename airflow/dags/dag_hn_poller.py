from airflow import DAG
from airflow.operators.empty import EmptyOperator
from datetime import datetime

with DAG(
    dag_id="scipulse_hn_poller",
    start_date=datetime(2024, 1, 1),
    schedule=None,
    catchup=False,
    tags=["scipulse"],
) as dag:
    start = EmptyOperator(task_id="start")