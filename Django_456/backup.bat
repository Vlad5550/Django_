@echo off
REM LAB 6, TASK 1: exportă datele tuturor tabelelor create de aplicație.
REM auth_user este inclus și el, deoarece DateUtilizator are legătură cu User.
REM --column-inserts generează comenzi INSERT cu numele coloanelor.

set PGPASSWORD=vlad
pg_dump -h localhost -p 5432 -U vlad -d 2026 --data-only --column-inserts -t "public.atelier_ciocolata_*" -t "public.auth_user" -f "%~dp0backup_lab6.sql"

IF ERRORLEVEL 1 (
    echo Backup-ul a esuat. Verifica PostgreSQL si datele de conectare.
) ELSE (
    echo Backup creat: backup_lab6.sql
)

set PGPASSWORD=
pause
