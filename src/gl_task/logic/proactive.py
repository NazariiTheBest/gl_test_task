import json
import re

from gl_task.data import todo
from gl_task.logic import llm, prompts, tools
from gl_task.logic.agent import COMMON_WORDS

# on startup and after a task update the bot checks its to-do list,
# everything here was tested in experiments/11


def check_tasks(settings, start, offered, log):
    # on startup the bot reminds the user of their tasks and offers its oldest task,
    # after an update it offers its oldest task that was not offered yet
    tasks = todo.open_tasks()
    user_tasks = []
    if start:
        user_tasks = [task["text"] for task in tasks if task["who"] == "you"]
    bot_tasks = [task for task in tasks if task["who"] == "bot" and task["id"] not in offered]
    bot_task = bot_tasks[0] if bot_tasks else None

    step = {
        "type": "todo",
        "start": start,
        "user_tasks": user_tasks,
        "bot_task": bot_task,
        "template": "",
        "written": "",
        "good": False,
    }
    log.append(step)
    if not user_tasks and not bot_task:
        return "", None

    bot_text = bot_task["text"] if bot_task else None
    step["template"] = template(start, user_tasks, bot_text)
    # the model only rewrites the message in the style of the persona,
    # if it loses a task or the question, the template is shown
    step["written"] = llm.write(prompts.rewrite_prompt(settings, start, step["template"]), log, "to-do check")
    step["good"] = good_message(step["written"], user_tasks, bot_text)

    text = step["template"]
    if step["good"]:
        text = step["written"]
    if bot_task:
        return text, bot_task["id"]
    return text, None


def template(start, user_tasks, bot_task):
    # the message from the task description, the code writes it
    text = ""
    if start:
        text = "Hi! "
    if user_tasks:
        text += "Don't forget: " + ", ".join(small(task) for task in user_tasks) + ". "
    if bot_task:
        text += "I see we still need to " + small(bot_task) + ". Shall I do it now?"
    return text.strip()


def small(text):
    # "Find a hotel" -> "find a hotel", to put it in the middle of a sentence
    text = text.rstrip(".")
    return text[:1].lower() + text[1:]


def good_message(text, user_tasks, bot_task):
    # half the words of every task, the question at the end and no new numbers,
    # this check let no bad message through (check 2 in experiments/11)
    tasks = user_tasks + [bot_task] if bot_task else user_tasks
    words = set(re.findall(r"[a-z0-9']+", text.lower()))
    for task in tasks:
        need = set(re.findall(r"[a-z0-9']+", task.lower())) - COMMON_WORDS
        if len(need & words) * 2 < len(need):
            return False
    if bot_task and re.findall(r"[.!?]", text)[-1:] != ["?"]:
        return False
    # a number that is not in the tasks is made up, like a price
    numbers = set(re.findall(r"\d+", text)) - set(re.findall(r"\d+", " ".join(tasks)))
    return not numbers


def after_answer(settings, steps, offer, offered, log):
    # returns the text to add to the answer and the offered task,
    # the offer stays until its task is closed or the bot offers another one
    closed = offer is not None and close_if_done(offer, steps, log)
    if not closed and not tasks_changed(steps):
        return "", offer

    text, new_offer = check_tasks(settings, False, offered, log)
    if new_offer is None and not closed:
        new_offer = offer
    return text, new_offer


def tasks_changed(steps):
    # a task update: the bot added or closed a task in this answer
    for step in steps:
        if re.fullmatch(r"Tool result: Task \d+ (added|is done)\.", step["content"]):
            return True
    return False


def close_if_done(number, steps, log):
    # True if the offered task is done now
    task = None
    for t in todo.open_tasks():
        if t["id"] == number:
            task = t
    if task is None:
        # it was already closed in this answer
        return True

    # only the search and the weather can do the bot's tasks,
    # without them nothing is asked (see experiments/11)
    used = ""
    for i in range(0, len(steps), 2):
        decision = json.loads(steps[i]["content"])
        if decision["action"] in ["search", "weather"]:
            details = {k: v for k, v in decision.items() if k not in ["thought", "action"]}
            result = " ".join(steps[i + 1]["content"].removeprefix("Tool result: ").split())
            used += f"- {decision['action']} {json.dumps(details)} -> {result[:200]}\n"
    if not used:
        return False

    message = {"role": "user", "content": f'Task: "{task["text"]}"\nTools you used:\n{used}'}
    found = llm.decide(prompts.DONE_RULES, [message], prompts.DONE_SCHEMA, log, "task done")
    done = found.get("done") is True
    log.append({
        "type": "done",
        "task": task,
        "thought": found.get("thought", ""),
        "done": done,
    })
    if done:
        tools.complete_task(number, log)
    return done
