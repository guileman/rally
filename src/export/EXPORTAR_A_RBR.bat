@echo off
chcp 65001 >nul
title RBR Track Editor - Exportar a RBR
cd /d "%~dp0"
if not exist "%~dp0exportar_a_rbr.py" (
  echo.
  echo  Primero descomprimi el .zip completo y ejecuta este archivo desde la carpeta descomprimida.
  echo.
  pause
  exit /b 1
)
set "BL="
for %%V in (5.2) do (
  if exist "%ProgramFiles%\Blender Foundation\Blender %%V\blender.exe" set "BL=%ProgramFiles%\Blender Foundation\Blender %%V\blender.exe"
)
if defined RBR_BLENDER set "BL=%RBR_BLENDER%"
if not defined BL (
  echo.
  echo  No encuentro Blender 5.2 en Archivos de programa.
  set /p "BL=  Arrastra aca blender.exe y apreta Enter: "
)
set "BL=%BL:"=%"
"%BL%" --background --python-exit-code 1 --python "%~dp0exportar_a_rbr.py" -- %*
echo.
if errorlevel 1 (echo  NO SE EXPORTO. Mira el mensaje de arriba o el archivo informe_exportacion.txt) else (echo  LISTO.)
echo.
if not defined RBR_SIN_PAUSA pause
