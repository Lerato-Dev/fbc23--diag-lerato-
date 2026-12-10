# Runs every test (unit + API) with coverage, in one command, from the api folder:
#
#   .\scripts\test.ps1
#
# Why this script: the API tests need TEST_DATABASE_URL, and a variable set by hand is
# lost when the terminal closes. Without it the API tests are skipped and coverage
# fails at about 57%. This script sets it every time, so that cannot happen.
# Extra arguments go to pytest, e.g.  .\scripts\test.ps1 --cov-report=html

$ErrorActionPreference = "Stop"

# The throwaway test database from the README ("Run the tests on your machine").
$TestDbContainer = "taskapi-testdb"
$env:TEST_DATABASE_URL = "postgresql+psycopg://postgres:test@localhost:5433/postgres"

# Start the container if it is stopped (after a reboot, for example). "docker start"
# does nothing to a container that is already running.
docker start $TestDbContainer | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Could not start '$TestDbContainer'. Is Docker Desktop running? First time: see the README."
}

# Run from the api folder whichever folder the script was started from, so pytest
# finds pytest.ini and .coveragerc.
Set-Location (Split-Path $PSScriptRoot -Parent)
.venv\Scripts\python -m pytest --cov @args
exit $LASTEXITCODE
