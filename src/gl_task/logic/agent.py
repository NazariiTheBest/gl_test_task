import json
import re

from gl_task.data import memory, todo
from gl_task.logic import llm, prompts, tools

MAX_STEPS = 5
# only old facts this close to a new one are compared with it,
# in experiments/09 real changes were up to 0.49 and wrong ones from 0.59
CLOSE = 0.55
# words that say nothing about the user
COMMON_WORDS = set("""the a an and or but so to of in on at for with from about
i i'm i've me my you your it it's this that what what's who how
is am are was were be been has have had do does did can can't don't will would
he she his her we our us they them their user""".split())

# every function gets the log of the last question and adds to it what it did,
# the Under the Hood page shows it


def run(settings, history, steps, facts, log):
    # the loop: Thought -> Tool -> Observation, until the model chooses reply
    # steps are kept by the page, so after an interruption the loop goes on
    # from the last finished step and nothing is done twice (see experiments/08)
    while len(steps) < MAX_STEPS * 2:
        tasks = todo.open_tasks()
        decision = llm.decide(
            prompts.decision_prompt(settings, tasks, facts),
            history + steps,
            prompts.decision_schema([task["id"] for task in tasks]),
            log,
            "decision",
        )
        step = {
            "type": "step",
            "decision": decision,
            "result": None,
        }
        log.append(step)
        if decision["action"] == "reply":
            return
        if already_done(decision, steps):
            step["result"] = "Not done again, it was already done."
            return

        yield "doing", decision
        result = use_tool(decision, log)
        step["result"] = result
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


def use_tool(decision, log):
    if decision["action"] == "search":
        return tools.search(decision["query"])
    if decision["action"] == "weather":
        return tools.weather(decision["city"])
    if decision["action"] == "add_task":
        return tools.add_task(decision["text"], decision["can_search"])
    if decision["action"] == "complete_task":
        return tools.complete_task(decision["task_id"], log)
    return tools.list_tasks()


def answer(settings, history, steps, facts, log):
    extra = ""
    results = [step["content"].removeprefix("Tool result: ") for step in steps if step["role"] == "user"]
    if results:
        extra = "Tool results:\n" + "\n\n".join(results) + "\n\n"
    extra += prompts.persona_reminder(settings)

    return llm.stream_answer(prompts.reply_prompt(settings, facts), history, extra, log)


def recall(history, log):
    # the 5 facts closest to the user's last message (see experiments/05),
    # the same facts are used for all the decisions and the answer
    found = memory.find(history[-1]["content"], 5)
    log.append({
        "type": "search",
        "query": history[-1]["content"],
        "found": found,
    })
    return [fact["text"] for fact in found]


def remember(history, log):
    # after the answer the bot decides itself what to keep about the user (see experiments/05)
    # the last message in the history is the user's
    message = history[-1]["content"]
    found = llm.decide(prompts.SAVE_RULES, history[-1:], prompts.SAVE_SCHEMA, log, "memory")
    proposed = found.get("facts", [])
    new_facts = [fact for fact in proposed if from_message(fact, message)]
    step = {
        "type": "memory",
        "thought": found.get("thought", ""),
        "dropped": [fact for fact in proposed if fact not in new_facts],
        "compared": [],
        "saved": new_facts,
    }
    log.append(step)

    # a new fact is compared with each very similar old one,
    # one list of all of them made the model throw away true facts (see experiments/09)
    for fact in new_facts:
        for old in memory.find(fact, 3):
            if old["distance"] <= CLOSE:
                result = compare(old["text"], fact, log)
                step["compared"].append({
                    "old": old["text"],
                    "distance": old["distance"],
                    "answer": result.get("answer"),
                    "thought": result.get("thought", ""),
                })
                if result.get("answer") in ["same", "replaces"]:
                    memory.replace(old["id"], fact)
    for fact in new_facts:
        memory.save(fact)


def from_message(fact, message):
    # for "What do you know about me?" the model copies facts from the examples in its prompt,
    # so a fact has to have a word from the message, a common one does not count (see experiments/10)
    words = set(re.findall(r"[a-z0-9']+", message.lower())) - COMMON_WORDS
    for word in re.findall(r"[a-z0-9']+", fact.lower()):
        if word in words:
            return True
    return False


def compare(old, new, log):
    message = {"role": "user", "content": f'Old: "{old}"\nNew: "{new}"'}
    return llm.decide(prompts.COMPARE_RULES, [message], prompts.COMPARE_SCHEMA, log, "comparison")
