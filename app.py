from datetime import datetime, timezone
import os
import sqlite3
from flask import Flask, jsonify, render_template, request

VALID_PRIORITIES = {"High", "Medium", "Low"}


def create_app(db_path: str | None = None) -> Flask:
    app = Flask(__name__)
    app.config["DATABASE_PATH"] = (
        db_path or os.environ.get("DATABASE_PATH") or "studysprint.db"
    )

    def get_db_connection() -> sqlite3.Connection:
        path = app.config["DATABASE_PATH"]
        parent_dir = os.path.dirname(path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db() -> None:
        with get_db_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    course TEXT NOT NULL,
                    due_date TEXT NOT NULL,
                    priority TEXT NOT NULL CHECK (priority IN ('High', 'Medium', 'Low')),
                    completed INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def serialize_task(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "title": row["title"],
            "course": row["course"],
            "due_date": row["due_date"],
            "priority": row["priority"],
            "completed": bool(row["completed"]),
            "created_at": row["created_at"],
        }

    init_db()

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/health")
    def health():
        try:
            with get_db_connection() as conn:
                conn.execute("SELECT 1").fetchone()
            return jsonify({"status": "healthy", "database": "connected"}), 200
        except sqlite3.Error as exc:
            return jsonify({"status": "unhealthy", "error": str(exc)}), 500

    @app.get("/api/tasks")
    def list_tasks():
        with get_db_connection() as conn:
            rows = conn.execute(
                """
                SELECT id, title, course, due_date, priority, completed, created_at
                FROM tasks
                ORDER BY completed ASC, due_date ASC, id ASC
                """
            ).fetchall()
        return jsonify([serialize_task(r) for r in rows]), 200

    @app.post("/api/tasks")
    def create_task():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid JSON payload"}), 400

        title = str(payload.get("title", "")).strip()
        course = str(payload.get("course", "")).strip()
        due_date = str(payload.get("due_date", "")).strip()
        priority = str(payload.get("priority", "")).strip()

        if not title or not course or not due_date:
            return (
                jsonify({"error": "title, course, and due_date are required"}),
                400,
            )

        if priority not in VALID_PRIORITIES:
            return (
                jsonify({"error": "priority must be one of: High, Medium, Low"}),
                400,
            )

        created_at = datetime.now(timezone.utc).isoformat()

        with get_db_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tasks (title, course, due_date, priority, completed, created_at)
                VALUES (?, ?, ?, ?, 0, ?)
                """,
                (title, course, due_date, priority, created_at),
            )
            conn.commit()
            task_id = cursor.lastrowid
            row = conn.execute(
                """
                SELECT id, title, course, due_date, priority, completed, created_at
                FROM tasks WHERE id = ?
                """,
                (task_id,),
            ).fetchone()

        return jsonify(serialize_task(row)), 201

    @app.patch("/api/tasks/<int:task_id>")
    def update_task(task_id: int):
        payload = request.get_json(silent=True)
        if payload is not None and not isinstance(payload, dict):
            return jsonify({"error": "Invalid JSON payload"}), 400
        payload = payload or {}

        with get_db_connection() as conn:
            existing = conn.execute(
                """
                SELECT id, title, course, due_date, priority, completed, created_at
                FROM tasks WHERE id = ?
                """,
                (task_id,),
            ).fetchone()

            if existing is None:
                return jsonify({"error": "Task not found"}), 404

            if "completed" in payload:
                if not isinstance(payload["completed"], bool) and payload["completed"] not in (0, 1):
                    return jsonify({"error": "completed must be a boolean"}), 400
                new_completed = 1 if payload["completed"] else 0
            else:
                new_completed = 0 if existing["completed"] else 1

            new_title = (
                str(payload["title"]).strip() if "title" in payload else existing["title"]
            )
            new_course = (
                str(payload["course"]).strip()
                if "course" in payload
                else existing["course"]
            )
            new_due_date = (
                str(payload["due_date"]).strip()
                if "due_date" in payload
                else existing["due_date"]
            )
            new_priority = (
                str(payload["priority"]).strip()
                if "priority" in payload
                else existing["priority"]
            )

            if not new_title or not new_course or not new_due_date:
                return jsonify({"error": "Fields cannot be empty"}), 400
            if new_priority not in VALID_PRIORITIES:
                return (
                    jsonify({"error": "priority must be one of: High, Medium, Low"}),
                    400,
                )

            conn.execute(
                """
                UPDATE tasks
                SET title = ?, course = ?, due_date = ?, priority = ?, completed = ?
                WHERE id = ?
                """,
                (new_title, new_course, new_due_date, new_priority, new_completed, task_id),
            )
            conn.commit()
            updated = conn.execute(
                """
                SELECT id, title, course, due_date, priority, completed, created_at
                FROM tasks WHERE id = ?
                """,
                (task_id,),
            ).fetchone()

        return jsonify(serialize_task(updated)), 200

    @app.delete("/api/tasks/<int:task_id>")
    def delete_task(task_id: int):
        with get_db_connection() as conn:
            cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            conn.commit()
            if cursor.rowcount == 0:
                return jsonify({"error": "Task not found"}), 404

        return jsonify({"deleted": True, "id": task_id}), 200

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    app.run(host="0.0.0.0", port=port)
