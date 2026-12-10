from __future__ import annotations

import csv
import io
import secrets
import sqlite3
from datetime import date, datetime
from pathlib import Path

from flask import (
    Flask,
    Response,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)


MEAL_TYPES = {
    "cafe": "Café da manhã",
    "lanche_manha": "Lanche da manhã",
    "almoco": "Almoço",
    "lanche_tarde": "Lanche da tarde",
}

DEMO_STUDENTS = [
    ("2026001", "Ana Clara Souza", "1º ano · Informática"),
    ("2026002", "Bruno Martins Lima", "1º ano · Informática"),
    ("2026003", "Camila Rocha Alves", "2º ano · Administração"),
    ("2026004", "Daniel Ferreira Costa", "2º ano · Administração"),
    ("2026005", "Eduarda Santos Melo", "3º ano · Informática"),
    ("2026006", "Felipe Oliveira Nunes", "3º ano · Informática"),
    ("2026007", "Gabriela Ribeiro Silva", "1º ano · Meio Ambiente"),
    ("2026008", "Henrique Barros Dias", "2º ano · Meio Ambiente"),
]


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=secrets.token_hex(32),
        DATABASE=str(Path(app.instance_path) / "alimentacao.sqlite3"),
    )
    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    _initialize_database(app)

    @app.before_request
    def ensure_csrf_token() -> None:
        session.setdefault("_csrf_token", secrets.token_hex(32))

    @app.teardown_appcontext
    def close_database(_error: BaseException | None = None) -> None:
        connection = g.pop("database", None)
        if connection is not None:
            connection.close()

    @app.context_processor
    def provide_template_values() -> dict:
        return {
            "csrf_token": session.get("_csrf_token", ""),
            "meal_types": MEAL_TYPES,
        }

    @app.get("/")
    def index() -> str | Response:
        raw_date = request.args.get("date", date.today().isoformat())
        try:
            selected_date = date.fromisoformat(raw_date)
        except ValueError:
            flash("Selecione uma data válida.", "error")
            return redirect(url_for("index"))

        selected_meal = request.args.get("meal", "almoco")
        if selected_meal not in MEAL_TYPES:
            selected_meal = "almoco"

        search = request.args.get("q", "").strip()[:80]
        connection = _get_database()
        students = connection.execute(
            """
            SELECT s.id, s.registration, s.name, s.class_name,
                   m.id AS meal_id, m.served_at
            FROM students AS s
            LEFT JOIN meals AS m
              ON m.student_id = s.id
             AND m.service_date = ?
             AND m.meal_type = ?
            WHERE s.active = 1
              AND (? = '' OR s.name LIKE ? OR s.registration LIKE ?
                   OR s.class_name LIKE ?)
            ORDER BY s.name COLLATE NOCASE
            """,
            (
                selected_date.isoformat(),
                selected_meal,
                search,
                f"%{search}%",
                f"%{search}%",
                f"%{search}%",
            ),
        ).fetchall()

        totals = connection.execute(
            "SELECT COUNT(*) AS count FROM students WHERE active = 1"
        ).fetchone()["count"]
        served = connection.execute(
            """
            SELECT COUNT(*) AS count FROM meals
            WHERE service_date = ? AND meal_type = ?
            """,
            (selected_date.isoformat(), selected_meal),
        ).fetchone()["count"]
        daily_meals = connection.execute(
            "SELECT COUNT(*) AS count FROM meals WHERE service_date = ?",
            (selected_date.isoformat(),),
        ).fetchone()["count"]
        recent_meals = connection.execute(
            """
            SELECT s.name, s.registration, s.class_name,
                   m.meal_type, m.served_at
            FROM meals AS m
            JOIN students AS s ON s.id = m.student_id
            WHERE m.service_date = ?
            ORDER BY m.served_at DESC, m.id DESC
            LIMIT 8
            """,
            (selected_date.isoformat(),),
        ).fetchall()

        meals_by_type = {
            row["meal_type"]: row["count"]
            for row in connection.execute(
                """
                SELECT meal_type, COUNT(*) AS count FROM meals
                WHERE service_date = ? GROUP BY meal_type
                """,
                (selected_date.isoformat(),),
            ).fetchall()
        }
        served = min(served, totals)

        return render_template(
            "index.html",
            students=students,
            recent_meals=recent_meals,
            meals_by_type=meals_by_type,
            total_students=totals,
            served=served,
            pending=max(totals - served, 0),
            daily_meals=daily_meals,
            selected_date=selected_date.isoformat(),
            selected_meal=selected_meal,
            search=search,
            is_today=selected_date == date.today(),
            selected_date_label=_format_date(selected_date),
        )

    @app.post("/alunos")
    def add_student() -> Response:
        _validate_csrf()
        registration = request.form.get("registration", "").strip()[:30]
        name = request.form.get("name", "").strip()[:100]
        class_name = request.form.get("class_name", "").strip()[:60]
        if not registration or not name or not class_name:
            flash("Preencha todos os campos para cadastrar o aluno.", "error")
            return redirect(url_for("index"))

        try:
            connection = _get_database()
            with connection:
                connection.execute(
                    """
                    INSERT INTO students (registration, name, class_name)
                    VALUES (?, ?, ?)
                    """,
                    (registration, name, class_name),
                )
        except sqlite3.IntegrityError:
            flash("Já existe um aluno com essa matrícula.", "error")
            return redirect(url_for("index"))

        flash(f"{name} foi cadastrado com sucesso.", "success")
        return redirect(url_for("index"))

    @app.post("/refeicoes")
    def record_meal() -> Response:
        _validate_csrf()
        meal_type = request.form.get("meal_type", "")
        try:
            student_id = int(request.form.get("student_id", ""))
        except ValueError:
            flash("Selecione um aluno válido.", "error")
            return redirect(url_for("index"))

        if meal_type not in MEAL_TYPES:
            flash("Selecione um tipo de refeição válido.", "error")
            return redirect(url_for("index"))

        connection = _get_database()
        student = connection.execute(
            "SELECT name FROM students WHERE id = ? AND active = 1",
            (student_id,),
        ).fetchone()
        if student is None:
            flash("O aluno não foi encontrado ou está inativo.", "error")
            return redirect(url_for("index"))

        now = datetime.now()
        try:
            with connection:
                connection.execute(
                    """
                    INSERT INTO meals (student_id, meal_type, service_date, served_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        student_id,
                        meal_type,
                        date.today().isoformat(),
                        now.strftime("%H:%M:%S"),
                    ),
                )
        except sqlite3.IntegrityError:
            flash(
                f"{student['name']} já recebeu {MEAL_TYPES[meal_type].lower()} hoje.",
                "error",
            )
            return redirect(url_for("index", meal=meal_type))

        flash(f"Refeição registrada para {student['name']}.", "success")
        return redirect(url_for("index", meal=meal_type))

    @app.get("/relatorio.csv")
    def download_report() -> Response:
        raw_date = request.args.get("date", date.today().isoformat())
        try:
            selected_date = date.fromisoformat(raw_date)
        except ValueError:
            abort(400, description="A data do relatório é inválida.")

        meals = _get_database().execute(
            """
            SELECT s.registration, s.name, s.class_name,
                   m.meal_type, m.service_date, m.served_at
            FROM meals AS m
            JOIN students AS s ON s.id = m.student_id
            WHERE m.service_date = ?
            ORDER BY m.served_at, s.name COLLATE NOCASE
            """,
            (selected_date.isoformat(),),
        ).fetchall()
        output = io.StringIO(newline="")
        writer = csv.writer(output, delimiter=";")
        writer.writerow(
            ["Matrícula", "Aluno", "Turma", "Refeição", "Data", "Horário"]
        )
        for meal in meals:
            writer.writerow(
                [
                    meal["registration"],
                    meal["name"],
                    meal["class_name"],
                    MEAL_TYPES[meal["meal_type"]],
                    meal["service_date"],
                    meal["served_at"],
                ]
            )

        filename = f"refeicoes-{selected_date.isoformat()}.csv"
        return Response(
            "\ufeff" + output.getvalue(),
            content_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return app


def _get_database() -> sqlite3.Connection:
    if "database" not in g:
        connection = sqlite3.connect(current_app.config["DATABASE"])
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.database = connection
    return g.database


def _validate_csrf() -> None:
    submitted = request.form.get("csrf_token", "")
    expected = session.get("_csrf_token", "")
    if not expected or not secrets.compare_digest(submitted, expected):
        abort(400, description="A sessão do formulário expirou. Atualize a página.")


def _format_date(value: date) -> str:
    weekdays = (
        "segunda-feira",
        "terça-feira",
        "quarta-feira",
        "quinta-feira",
        "sexta-feira",
        "sábado",
        "domingo",
    )
    months = (
        "janeiro",
        "fevereiro",
        "março",
        "abril",
        "maio",
        "junho",
        "julho",
        "agosto",
        "setembro",
        "outubro",
        "novembro",
        "dezembro",
    )
    return (
        f"{weekdays[value.weekday()]}, {value.day} de "
        f"{months[value.month - 1]} de {value.year}"
    )


def _initialize_database(app: Flask) -> None:
    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                registration TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                class_name TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS meals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL REFERENCES students(id),
                meal_type TEXT NOT NULL CHECK (
                    meal_type IN ('cafe', 'lanche_manha', 'almoco', 'lanche_tarde')
                ),
                service_date TEXT NOT NULL,
                served_at TEXT NOT NULL,
                UNIQUE (student_id, service_date, meal_type)
            );
            """
        )
        count = connection.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        if count == 0:
            connection.executemany(
                """
                INSERT INTO students (registration, name, class_name)
                VALUES (?, ?, ?)
                """,
                DEMO_STUDENTS,
            )
            demo_meals = (
                (1, "almoco", "11:42:00"),
                (2, "almoco", "11:46:00"),
                (3, "almoco", "11:51:00"),
                (4, "lanche_manha", "09:34:00"),
            )
            connection.executemany(
                """
                INSERT INTO meals (student_id, meal_type, service_date, served_at)
                VALUES (?, ?, ?, ?)
                """,
                [
                    (student_id, meal_type, date.today().isoformat(), served_at)
                    for student_id, meal_type, served_at in demo_meals
                ],
            )
        connection.commit()
    finally:
        connection.close()


if __name__ == "__main__":
    create_app().run()
