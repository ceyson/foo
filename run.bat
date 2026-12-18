@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
if /i "%~1"=="--setup" goto setup
if /i "%~1"=="--rebuild-env" goto rebuild
python scripts\bootstrap.py --run %*
goto finished
:setup
python scripts\bootstrap.py --setup
goto finished
:rebuild
python scripts\bootstrap.py --rebuild-env
:finished
set "rc=%errorlevel%"
popd
exit /b %rc%
