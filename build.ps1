# Gera dist\ONZZVoice\ONZZVoice.exe e, se o Inno Setup estiver instalado, o instalador.
# Uso: .\build.ps1 -Python caminho\do\python.exe   (com PySide6, vosk, sounddevice, pywin32, numpy, pyinstaller)
param([string]$Python = "python")
Set-Location $PSScriptRoot
& $Python -m PyInstaller --noconfirm --clean --windowed --name ONZZVoice `
    --icon assets\icon.ico --add-data "assets;assets" `
    --collect-all vosk --collect-all edge_tts --collect-data certifi --collect-all faster_whisper --collect-all ctranslate2 --collect-all tokenizers --collect-all av --add-data "engine;engine" --hidden-import win32job --hidden-import psutil --hidden-import win32com.client --hidden-import pythoncom `
    --exclude-module tkinter main.py
if ($LASTEXITCODE -ne 0) { exit 1 }
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "C:\Program Files (x86)\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if ($iscc) { & $iscc installer.iss } else { Write-Host "Inno Setup não encontrado: só o executável foi gerado." }
