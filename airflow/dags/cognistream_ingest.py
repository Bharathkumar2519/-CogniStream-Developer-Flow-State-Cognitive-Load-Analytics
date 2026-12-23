import pendulum
from airflow.decorators import dag, task

START_DATE = pendulum.datetime(2026, 12, 7, tz="UTC")  # <-- change to earliest data/raw folder

@dag(dag_id="cognistream_ingest", start_date=START_DATE, schedule="@daily",
     catchup=True, max_active_runs=1, tags=["cognistream"])
def ingest():
    for src in ["github", "slack", "ide", "jira"]:
        @task(task_id=f"extract_{src}")
        def run(source=src, ds=None):
            from pipeline.extract import extract
            return extract(source, ds)
        run()

ingest()