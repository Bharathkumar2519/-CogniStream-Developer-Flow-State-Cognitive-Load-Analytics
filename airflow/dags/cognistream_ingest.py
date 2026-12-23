import pendulum
from airflow.decorators import dag, task

START_DATE = pendulum.datetime(2026, 12, 7, tz="UTC")  # earliest data/raw folder
SOURCES = ["github", "slack", "ide", "jira"]


@dag(
    dag_id="cognistream_ingest",
    start_date=START_DATE,
    schedule="@daily",
    catchup=True,
    max_active_runs=1,
    tags=["cognistream"],
)
def ingest():
    for src in SOURCES:

        @task(task_id=f"extract_{src}")
        def extract_task(source=src, ds=None):
            from pipeline.extract import extract
            return extract(source, ds)

        @task(task_id=f"load_{src}")
        def load_task(path, source=src, ds=None):
            from pipeline.transform import transform
            from pipeline.load import load
            return load(source, ds, transform(source, ds))

        load_task(extract_task())


ingest()