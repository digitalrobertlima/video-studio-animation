@echo off
rem Liga este PC ao painel do estudio, uma vez so.
chcp 65001 >nul
cd /d "%~dp0"
set "PY=%ProgramFiles%\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe"
rem Tudo entre parenteses: o git pull pode trocar este arquivo enquanto ele roda.
(
  git pull --ff-only
  "%PY%" scripts\ajudar.py
  pause
  exit /b
)
