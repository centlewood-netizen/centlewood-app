@echo off
set "DJANGO_DEBUG=1"

powershell.exe -NoProfile -Command "try { $null = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/static/admin/css/base.css' -UseBasicParsing -TimeoutSec 2; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    powershell.exe -NoProfile -Command "try { $null = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/healthz/' -UseBasicParsing -TimeoutSec 2; exit 0 } catch { exit 1 }" >nul 2>&1
    if not errorlevel 1 (
        echo ERROR: Django is running on port 8000 but is not serving static files.
        echo Stop the existing Django process, then run this script again to enable the admin theme.
        exit /b 1
    )
)

powershell.exe -NoProfile -Command "try { $null = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/healthz/' -UseBasicParsing -TimeoutSec 2; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    start "Centlewood backend" /D "%~dp0" "%~dp0env\Scripts\python.exe" "%~dp0manage.py" runserver 127.0.0.1:8000
)

for /L %%I in (1,1,30) do (
    powershell.exe -NoProfile -Command "try { $null = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/healthz/' -UseBasicParsing -TimeoutSec 2; exit 0 } catch { exit 1 }" >nul 2>&1
    if not errorlevel 1 goto backend_ready
    powershell.exe -NoProfile -Command "Start-Sleep -Seconds 1" >nul 2>&1
)

echo ERROR: Django API did not become ready at http://127.0.0.1:8000/healthz/.
echo Check the backend window for startup errors before launching the frontend.
exit /b 1

:backend_ready
"%~dp0env\Scripts\python.exe" "%~dp0manage.py" migrate --fake-initial --noinput
if errorlevel 1 (
    echo ERROR: Django database migrations failed. Check the database connection and migration output above.
    exit /b 1
)

powershell.exe -NoProfile -Command "try { $null = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/static/admin/css/base.css' -UseBasicParsing -TimeoutSec 2; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    echo ERROR: Django started but its admin static files are unavailable.
    echo Check the backend window before launching the frontend.
    exit /b 1
)

powershell.exe -NoProfile -Command "try { $null = Invoke-WebRequest -Uri 'http://127.0.0.1:3000/fr/login/' -UseBasicParsing -TimeoutSec 2; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 start "Centlewood frontend" /D "%~dp0frontend" cmd /k "npm run dev"
