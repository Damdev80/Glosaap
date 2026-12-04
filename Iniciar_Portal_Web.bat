@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ================================================================
echo   Glosaap - Iniciando Portal Web para cualquier PC (LAN)
echo ================================================================

REM Intentar habilitar el puerto 8085 en el Firewall de Windows (si es Admin)
netsh advfirewall firewall show rule name="Glosaap Portal Web 8085" >nul 2>&1
if errorlevel 1 (
    netsh advfirewall firewall add rule name="Glosaap Portal Web 8085" dir=in action=allow protocol=TCP localport=8085 >nul 2>&1
    if errorlevel 1 (
        echo [Aviso] Si otro PC no logra conectar, ejecuta este .bat como Administrador
        echo         una sola vez para abrir el puerto 8085 en el Firewall de Windows.
    ) else (
        echo [OK] Regla de Firewall para puerto 8085 habilitada.
    )
)

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" run_web_api.py
) else (
    python run_web_api.py
)

pause
