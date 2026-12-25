# Run the compiled DataLens app locally. Stop with Ctrl+C.
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
if(!(Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
  python -m venv .venv
  & '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
  if($LASTEXITCODE -ne 0){throw 'Python dependencies failed'}
}
if(!(Test-Path -LiteralPath 'frontend/dist/index.html')) {
  Push-Location frontend
  npm ci
  if($LASTEXITCODE -ne 0){Pop-Location;throw 'npm ci failed'}
  npm run build
  if($LASTEXITCODE -ne 0){Pop-Location;throw 'Frontend build failed'}
  Pop-Location
}
Write-Host 'DataLens is available at http://127.0.0.1:8765'
& '.\.venv\Scripts\python.exe' -m uvicorn datalens.main:app --app-dir backend --host 127.0.0.1 --port 8765 --no-access-log

