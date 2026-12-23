# Abre scripts/preview_ui.py, espera la ventana y guarda una captura PNG.
# Uso: powershell -File scripts/capture_preview.ps1 <pantalla> <tema> <salida.png>
param(
    [string]$Pantalla = "componentes",
    [string]$Tema = "light",
    [string]$Salida = "preview.png",
    [int]$Espera = 9
)
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class W {
  [DllImport("user32.dll")] public static extern IntPtr FindWindow(string c, string t);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
  public struct RECT { public int L, T, R, B; }
}
"@
[W]::SetProcessDPIAware() | Out-Null
$raiz = Split-Path -Parent $PSScriptRoot
$py = Join-Path $raiz ".venv\Scripts\python.exe"
$proc = Start-Process -FilePath $py -ArgumentList @("scripts\preview_ui.py", $Pantalla, $Tema) -WorkingDirectory $raiz -PassThru -WindowStyle Normal
try {
    $h = [IntPtr]::Zero
    for ($i = 0; $i -lt 80 -and $h -eq [IntPtr]::Zero; $i++) {
        Start-Sleep -Milliseconds 500
        $w = Get-Process flet -ErrorAction SilentlyContinue |
            Where-Object { $_.MainWindowTitle -eq "GlosaapPreview" } | Select-Object -First 1
        if ($w) { $h = $w.MainWindowHandle }
    }
    if ($h -eq [IntPtr]::Zero) { throw "No aparecio la ventana GlosaapPreview" }
    Start-Sleep -Seconds $Espera
    # Si la ventana quedo minimizada, restaurarla sin traerla al frente.
    if ([W]::IsIconic($h)) { [W]::ShowWindow($h, 4) | Out-Null; Start-Sleep -Seconds 2 }
    $r = New-Object W+RECT
    [W]::GetWindowRect($h, [ref]$r) | Out-Null
    $ancho = $r.R - $r.L; $alto = $r.B - $r.T
    $bmp = New-Object System.Drawing.Bitmap $ancho, $alto
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    # Solo el contenido de la ventana de la vista previa (aunque otra la tape).
    $hdc = $g.GetHdc()
    [W]::PrintWindow($h, $hdc, 2) | Out-Null
    $g.ReleaseHdc($hdc)
    $bmp.Save($Salida, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    Write-Output "OK $Salida ${ancho}x${alto}"
} finally {
    Get-CimInstance Win32_Process -Filter "ParentProcessId=$($proc.Id)" -ErrorAction SilentlyContinue |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    Get-Process flet -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowTitle -eq "GlosaapPreview" } | Stop-Process -Force -ErrorAction SilentlyContinue
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -like "*preview_ui.py*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}
