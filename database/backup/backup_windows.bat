@echo off
REM ---------------------------------------------------------------------
REM  Windows backup of smart_tourism. Run from this folder:
REM     backup_windows.bat
REM  Restore:
REM     mysql -u root -p < dumps\smart_tourism_YYYYMMDD.sql
REM  Schedule daily with Task Scheduler -> Create Basic Task -> this file.
REM  If mysqldump is not found, add  C:\Program Files\MySQL\MySQL Server 8.0\bin  to PATH.
REM ---------------------------------------------------------------------
set DB=smart_tourism
if not exist dumps mkdir dumps
for /f "tokens=1-3 delims=/-. " %%a in ("%date%") do set STAMP=%%c%%b%%a
mysqldump -u root -p --single-transaction --routines --triggers --events --databases %DB% > dumps\%DB%_%STAMP%.sql
echo Backup written to dumps\%DB%_%STAMP%.sql
pause
