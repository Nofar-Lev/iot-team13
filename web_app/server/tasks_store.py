"""by israa"""

import json
from pathlib import Path

class TasksStore:
    """Keeps the to-do list in a small file."""

    def __init__(self, path):
        self.path = Path(path)
        self.tasks = []
        if self.path.exists():
            self.tasks = json.loads(self.path.read_text(encoding="utf-8"))

    def _save(self):
        self.path.write_text(json.dumps(self.tasks, ensure_ascii=False, indent=2), encoding="utf-8")

    def list(self):
        return self.tasks

    def add(self, text):
        text = text.strip()
        if not text:
            raise ValueError("task text is empty")
        task = {"id": max([t["id"] for t in self.tasks], default=0) + 1, "text": text, "done": False}
        self.tasks.append(task)
        self._save()
        return task

    def complete_by_text(self, text):
        for task in self.tasks:
            if not task["done"] and text.strip().lower() in task["text"].lower():
                task["done"] = True
                self._save()
                return True
        return False