@echo off
set PYEXE=%~dp0env\Scripts\python.exe
"%PYEXE%" -c "import sys; print(sys.executable)"
"%PYEXE%" -c "import typing_extensions; print('typing_extensions OK')"
