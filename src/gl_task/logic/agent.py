import json

from gl_task.data import todo
from gl_task.logic import llm, prompts, tools

MAX_STEPS = 5


def run(settings, history, steps):
    # the loop: Thought -> Tool -> Observation, until the model chooses reply
    # steps are kept by the page, so after an interruption the loop goes on
    # from the last finished step and nothing is done twice (experiments/08)
    pass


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
    pass


def answer(settings, history, steps):
    extra = ""
    results = [step["content"].removeprefix("Tool result: ") for step in steps if step["role"] == "user"]
    if results:
        extra = "Tool results:\n" + "\n\n".join(results) + "\n\n"
    extra += prompts.persona_reminder(settings)

    pass