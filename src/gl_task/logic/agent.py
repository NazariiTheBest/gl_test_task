import json

from gl_task.data import todo
from gl_task.logic import llm, prompts, tools

MAX_STEPS = 5


def run(settings, history, steps):
    # the loop: Thought -> Tool -> Observation, until the model chooses reply
    # steps are kept by the page, so after an interruption the loop goes on
    # from the last finished step and nothing is done twice (see experiments/08)
    while len(steps) < MAX_STEPS * 2:
        tasks = todo.open_tasks()
        decision = llm.decide(
            prompts.decision_prompt(settings, tasks),
            history + steps,
            prompts.decision_schema([task["id"] for task in tasks]),
        )
        if decision["action"] == "reply" or already_done(decision, steps):
            return

        yield "doing", decision
        result = use_tool(decision)
        steps.append({"role": "assistant", "content": json.dumps(decision)})
        steps.append({"role": "user", "content": "Tool result: " + result})
        yield "done", decision


def already_done(decision, steps):
    # sometimes the model repeats the same search, then it is time to answer
    new = {k: v for k, v in decision.items() if k != "thought"}
    for step in steps:
        if step["role"] == "assistant":
            old = json.loads(step["content"])
            if {k: v for k, v in old.items() if k != "thought"} == new:
                return True
    return False


def use_tool(decision):
    if decision["action"] == "search":
        return tools.search(decision["query"])
    if decision["action"] == "weather":
        return tools.weather(decision["city"])
    if decision["action"] == "add_task":
        return tools.add_task(decision["text"], decision["can_search"])
    if decision["action"] == "complete_task":
        return tools.complete_task(decision["task_id"])
    return tools.list_tasks()


def answer(settings, history, steps):
    extra = ""
    results = [step["content"].removeprefix("Tool result: ") for step in steps if step["role"] == "user"]
    if results:
        extra = "Tool results:\n" + "\n\n".join(results) + "\n\n"
    extra += prompts.persona_reminder(settings)

    return llm.stream_answer(prompts.reply_prompt(settings), history, extra)