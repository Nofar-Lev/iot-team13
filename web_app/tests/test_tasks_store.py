"""by israa"""

from server.tasks_store import TasksStore

def test_add_and_complete(tmp_path):
    store = TasksStore(tmp_path / "tasks.json")
    store.add("studying")
    assert store.list()[0]["text"] == "studying"
    assert store.complete_by_text("study") is True
    assert store.list()[0]["done"] is True

def test_survives_restart(tmp_path):
    path = tmp_path / "tasks.json"
    TasksStore(path).add("milk")
    assert TasksStore(path).list()[0]["text"] == "milk"