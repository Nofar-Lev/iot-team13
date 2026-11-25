
"""The to-do list addresses: read the list, and add a task.

(Later steps add: mark a task done, and tell the screens when the list changed.)
"""
from __future__ import annotations

"""by israa"""
from flask import Blueprint, jsonify, request

from .tasks_store import TasksStore

LONGEST_TASK_TEXT = 200


def create_tasks_api(store: TasksStore) -> Blueprint:
    tasks_api = Blueprint("tasks_api", __name__)

    @tasks_api.get("/api/tasks")
    def read_tasks():
        return jsonify({"tasks": store.list()})

    @tasks_api.post("/api/tasks")
    def add_task():
        body = request.get_json(silent=True)
        text = body.get("text") if isinstance(body, dict) else None
        if not isinstance(text, str) or not text.strip():
            return jsonify({"errors": ["The request must carry a task as JSON, like {\"text\": \"milk\"}."]}), 400
        if len(text) > LONGEST_TASK_TEXT:
            return jsonify({"errors": [f"The task text can have at most {LONGEST_TASK_TEXT} characters."]}), 400

        task = store.add(text)
        return jsonify(task), 201

    return tasks_api