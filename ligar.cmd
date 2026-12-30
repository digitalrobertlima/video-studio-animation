@echo off
rem Liga o painel do estudio. Deixe a janela aberta: fechou, o painel e a fila param.
chcp 65001 >nul
cd /d "%~dp0"
set "PY=%ProgramFiles%\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe"
rem Tudo entre parenteses: o git pull pode trocar este arquivo enquanto ele roda.
(
  git pull --ff-only
  "%PY%" scripts\painel.py --comandar
  pause
  exit /b
)
