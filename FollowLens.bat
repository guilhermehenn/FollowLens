@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "SCRIPT=%~dp0followlens.py"
set "PYTHON_EXE="
if not exist "%SCRIPT%" goto sem_script
set "_FOLLOWLENS_DROP="
set "FIRST=%~1"
if defined FIRST if "%~2"=="" if not "%FIRST:~0,1%"=="-" set "_FOLLOWLENS_DROP=1"
py -3 -I -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 set "PYTHON_EXE=py -3"
if defined PYTHON_EXE goto iniciar
python -I -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 set "PYTHON_EXE=python"
if defined PYTHON_EXE goto iniciar
echo FollowLens requer Python 3.10 ou mais recente.
echo https://www.python.org/downloads/
if not defined CI if not defined FIRST pause
if not defined CI if defined _FOLLOWLENS_DROP pause
exit /b 2

:iniciar
if not defined FIRST goto menu
if not defined _FOLLOWLENS_DROP goto opcoes
%PYTHON_EXE% -I -B -X utf8 "%SCRIPT%" --abrir -- "%~f1"
set "STATUS=%ERRORLEVEL%"
if not "%STATUS%"=="0" if not defined CI pause
exit /b %STATUS%

:opcoes
%PYTHON_EXE% -I -B -X utf8 "%SCRIPT%" %*
exit /b %ERRORLEVEL%

:menu
%PYTHON_EXE% -I -B -X utf8 "%SCRIPT%"
set "STATUS=%ERRORLEVEL%"
rem O codigo 1 so aparece em uma falha inesperada. A pausa permite ler a mensagem.
if "%STATUS%"=="1" if not defined CI pause
exit /b %STATUS%

:sem_script
echo O arquivo followlens.py nao foi encontrado ao lado deste iniciador.
echo Extraia todo o ZIP do FollowLens antes de abrir: clique com o botao direito
echo no ZIP, escolha "Extrair tudo" e abra o FollowLens.bat da pasta extraida.
if not defined CI pause
exit /b 2
