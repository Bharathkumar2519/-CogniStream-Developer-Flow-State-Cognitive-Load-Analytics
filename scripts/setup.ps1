Write-Host "Starting containers..."
docker compose up -d

Write-Host "Waiting for ClickHouse..."
for ($i = 0; $i -lt 60; $i++) {
    try { if ((Invoke-WebRequest http://localhost:8123/ping -UseBasicParsing).Content.Trim() -eq "Ok.") { break } } catch {}
    Start-Sleep 2
}

Write-Host "Creating tables and read-only user..."
foreach ($f in "init", "flow", "users") {
    Get-Content "clickhouse\$f.sql" -Raw | docker exec -i cs-clickhouse clickhouse-client -u cs --password cs_pass --multiquery
}

Write-Host "Waiting for Airflow to register the DAG (first boot takes a few minutes)..."
for ($i = 0; $i -lt 60; $i++) {
    docker exec cs-airflow airflow dags unpause cognistream_ingest 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { break }
    Start-Sleep 10
}

Write-Host ""
Write-Host "Setup done. Airflow is now backfilling one run per day (about 10 minutes)."
Write-Host "  Progress:  docker exec cs-airflow airflow dags list-runs -d cognistream_ingest"
Write-Host "  Airflow:   http://localhost:8080  (admin / docker exec cs-airflow cat /opt/airflow/standalone_admin_password.txt)"
Write-Host "  Dashboard: cd dashboard; npm install --legacy-peer-deps; npm run dev"
