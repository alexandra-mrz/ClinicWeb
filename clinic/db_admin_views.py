from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_GET

from .decorators import clinic_roles_required
from django.db import connection
import subprocess
from django.views.decorators.http import require_POST

BACKUP_ROOT = Path("C:/clinic_backups/database")


def file_time(timestamp):
    return datetime.fromtimestamp(
        timestamp,
        tz=timezone.get_current_timezone(),
    )


def list_daily_backups(warnings):
    directory = BACKUP_ROOT / "daily"
    rows = []

    try:
        if not directory.exists():
            warnings.append("Папка ежедневных копий пока отсутствует")
            return rows

        for path in directory.glob("clinic_daily_*.sql"):
            if path.is_symlink() or not path.is_file():
                continue

            stat = path.stat()

            rows.append(
                {
                    "name": path.name,
                    "created_at": file_time(stat.st_mtime),
                    "size": stat.st_size,
                }
            )

    except OSError:
        warnings.append(
            "Не удалось полностью прочитать папку ежедневных копий"
        )

    return sorted(
        rows,
        key=lambda row: row["name"],
        reverse=True,
    )


def list_cold_backups(warnings):
    directory = BACKUP_ROOT / "cold"
    rows = []

    try:
        if not directory.exists():
            warnings.append("Папка холодных копий пока отсутствует")
            return rows

        for path in directory.glob("mysql_cold_*"):
            if path.is_symlink() or not path.is_dir():
                continue

            marker = path / "COPY_COMPLETED.txt"
            stat = path.stat()

            rows.append(
                {
                    "name": path.name,
                    "created_at": file_time(stat.st_mtime),
                    "completed": marker.is_file(),
                }
            )

    except OSError:
        warnings.append(
            "Не удалось полностью прочитать папку холодных копий"
        )

    return sorted(
        rows,
        key=lambda row: row["name"],
        reverse=True,
    )

def translate_log(text):
    translations = {
        "Cold backup completed successfully": "Холодное копирование успешно завершено",
        "Cold backup started": "Начато холодное копирование",
        "Cold backup created:": "Холодная копия создана:",
        "Backup completed successfully": "Резервное копирование успешно завершено",
        "Backup started": "Начато резервное копирование",
        "Backup created:": "Резервная копия создана:",
        "Tables:": "Количество таблиц:",
        "Size in bytes:": "Размер в байтах:",
        "MySQL stopped. Copying files": "MySQL остановлена. Копирование файлов",
        "Stopping MySQL": "Остановка MySQL",
        "Starting MySQL": "Запуск MySQL",
        "MySQL is running": "MySQL запущена",
        "Robocopy exit code:": "Код завершения Robocopy:",
        "Another cold backup is already running": "Холодное копирование уже выполняется",
        "Another backup is already running": "Резервное копирование уже выполняется",
        "Administrator privileges are required": "Необходимы права администратора",
        "MySQL must be running before backup": "Перед копированием необходимо запустить MySQL",
        "MySQL is not stopped. Copy cancelled": "MySQL не остановлена. Копирование отменено",
        "Robocopy failed": "Ошибка копирования файлов",
        "Check MySQL service status before leaving": "Проверьте состояние службы MySQL",
        "ERROR:": "Ошибка:",
    }

    for original, translated in translations.items():
        text = text.replace(original, translated)

    return text


def read_latest_log(directory, pattern, title):
    result = {
        "title": title,
        "name": None,
        "text": "Журнал пока отсутствует",
    }

    try:
        candidates = [
            path
            for path in directory.glob(pattern)
            if path.is_file() and not path.is_symlink()
        ]

        if not candidates:
            return result

        latest = max(candidates, key=lambda path: path.name)
        result["name"] = latest.name

        with latest.open("rb") as stream:
            stream.seek(0, 2)
            length = stream.tell()
            offset = max(0, length - 65536)
            stream.seek(offset)
            content = stream.read()

        text = content.decode("utf-8-sig", errors="replace")

        if offset:
            text = "Показан конец журнала\n" + text

        result["text"] = translate_log(text) or "Журнал пуст"

    except OSError:
        result["text"] = "Не удалось прочитать журнал"

    return result


@clinic_roles_required("Администратор БД")
@require_GET
def db_admin_dashboard(request):
    warnings = []

    daily_backups = list_daily_backups(warnings)
    cold_backups = list_cold_backups(warnings)

    logs = [
        read_latest_log(
            BACKUP_ROOT / "logs",
            "backup_*.log",
            "Ежедневное резервное копирование",
        ),
        read_latest_log(
            BACKUP_ROOT / "logs",
            "cold_*.log",
            "Еженедельное холодное копирование",
        ),
        read_latest_log(
            Path(settings.BASE_DIR) / "maintenance_logs",
            "archive_*.log",
            "Автоматическая архивация",
        ),
    ]

    return render(
        request,
        "clinic/db_admin.html",
        {
            "daily_backups": daily_backups,
            "cold_backups": cold_backups,
            "logs": logs,
            "warnings": warnings,
            "backup_success": request.session.pop("backup_success", None),
            "backup_error": request.session.pop("backup_error", None),
        },
    )

@clinic_roles_required("Администратор БД")
@require_GET
def db_structure(request):
    tables = []
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT TABLE_NAME, ENGINE, TABLE_COLLATION
            FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_TYPE = 'BASE TABLE'
            ORDER BY TABLE_NAME
        """)
        table_rows = cursor.fetchall()

        for name, engine, collation in table_rows:
            quoted_name = connection.ops.quote_name(name)
            cursor.execute(f"SELECT COUNT(*) FROM {quoted_name}")
            count = cursor.fetchone()[0]

            cursor.execute("""
                SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE,
                       COLUMN_DEFAULT, COLUMN_KEY, EXTRA
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                AND TABLE_NAME = %s
                ORDER BY ORDINAL_POSITION
            """, [name])

            columns = []
            for row in cursor.fetchall():
                columns.append({
                    "name": row[0],
                    "type": row[1],
                    "nullable": row[2],
                    "default": row[3],
                    "key": row[4],
                    "extra": row[5],
                })

            cursor.execute("""
                SELECT COLUMN_NAME, REFERENCED_TABLE_NAME,
                       REFERENCED_COLUMN_NAME
                FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
                WHERE TABLE_SCHEMA = DATABASE()
                AND TABLE_NAME = %s
                AND REFERENCED_TABLE_NAME IS NOT NULL
                ORDER BY COLUMN_NAME
            """, [name])

            relations = []
            for row in cursor.fetchall():
                relations.append({
                    "column": row[0],
                    "table": row[1],
                    "referenced_column": row[2],
                })

            cursor.execute("""
                SELECT CONSTRAINT_NAME, CONSTRAINT_TYPE
                FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS
                WHERE TABLE_SCHEMA = DATABASE()
                AND TABLE_NAME = %s
                ORDER BY CONSTRAINT_TYPE, CONSTRAINT_NAME
            """, [name])

            constraints = []
            for row in cursor.fetchall():
                constraints.append({
                    "name": row[0],
                    "type": row[1],
                })

            tables.append({
                "name": name,
                "engine": engine,
                "collation": collation,
                "count": count,
                "columns": columns,
                "relations": relations,
                "constraints": constraints,
            })

        cursor.execute("""
            SELECT TRIGGER_NAME, EVENT_OBJECT_TABLE,
                   ACTION_TIMING, EVENT_MANIPULATION,
                   ACTION_STATEMENT
            FROM INFORMATION_SCHEMA.TRIGGERS
            WHERE TRIGGER_SCHEMA = DATABASE()
            ORDER BY EVENT_OBJECT_TABLE, TRIGGER_NAME
        """)

        triggers = []
        for row in cursor.fetchall():
            triggers.append({
                "name": row[0],
                "table": row[1],
                "timing": row[2],
                "event": row[3],
                "statement": row[4],
            })

        cursor.execute("SELECT DATABASE(), VERSION()")
        database_name, database_version = cursor.fetchone()

    return render(request, "clinic/db_structure.html", {
        "tables": tables,
        "triggers": triggers,
        "database_name": database_name,
        "database_version": database_version,
        "total_records": sum(table["count"] for table in tables),
    })

@clinic_roles_required("Администратор БД")
@require_POST
def db_backup_create(request):
    try:
        result = subprocess.run(
            [
                "schtasks.exe",
                "/Run",
                "/TN",
                "Клиника-ежедневная копия",
            ],
            capture_output=True,
            timeout=15,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if result.returncode == 0:
            request.session["backup_success"] = "Запрос на резервное копирование передан"
        else:
            request.session["backup_error"] = "Не удалось запустить резервное копирование"
    except (OSError, subprocess.TimeoutExpired):
        request.session["backup_error"] = "Не удалось запустить резервное копирование"
    return redirect("db_admin_dashboard")