import json
import os

FILE = "storage/todo.json"


def load_tasks():
    if not os.path.exists(FILE):
        return []
    with open(FILE, encoding="utf-8") as f:
        return json.load(f)


def save_tasks(tasks):
    os.makedirs("storage", exist_ok=True)
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(tasks, f, indent=2)


def open_tasks():
    return [task for task in load_tasks() if not task["done"]]


def add_task(text, who):
    tasks = load_tasks()
    number = max([task["id"] for task in tasks], default=0) + 1
    tasks.append({
        "id": number,
        "text": text,
        "who": who,
        "done": False,
    })
    save_tasks(tasks)
    return number


def complete_task(number):
    tasks = load_tasks()
    for task in tasks:
        if task["id"] == number:
            task["done"] = True
    save_tasks(tasks)
