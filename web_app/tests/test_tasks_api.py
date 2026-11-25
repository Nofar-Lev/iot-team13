from flask import Flask
from server.tasks_api import create_tasks_api
from server.tasks_store import TasksStore


def make_client(tmp_path):
    app = Flask(__name__)
    app.register_blueprint(create_tasks_api(TasksStore(tmp_path / "tasks.json")))
    return app.test_client()


def test_list_starts_empty(tmp_path):
    client = make_client(tmp_path)
    assert client.get("/api/tasks").get_json() == {"tasks": []}


def test_add_then_list(tmp_path):
    client = make_client(tmp_path)
    reply = client.post("/api/tasks", json={"text": "milk"})
    assert reply.status_code == 201
    assert client.get("/api/tasks").get_json()["tasks"][0]["text"] == "milk"


def test_rejects_empty_text(tmp_path):
    client = make_client(tmp_path)
    assert client.post("/api/tasks", json={"text": "  "}).status_code == 400
    assert client.post("/api/tasks", json={}).status_code == 400