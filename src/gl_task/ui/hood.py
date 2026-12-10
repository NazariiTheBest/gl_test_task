import json

import streamlit as st

from gl_task.data import memory
from gl_task.logic import llm


def show_hood():
    st.title("Under the Hood")
    # both come from the chat page, the log is only for the last question
    history = st.session_state.get("history", [])
    log = st.session_state.get("log", [])

    show_working_memory(history, log)
    show_storage(history)
    show_monologue(log)


def show_working_memory(history, log):
    st.header("Working Memory")
    # the chat is cut the same way before every call (see experiments/05)
    in_context = len(llm.cut_history(history))
    st.write(f"Chat: {len(history)} messages, {in_context} of them are in the context (limit {llm.MAX_HISTORY} characters)")

    calls = [entry for entry in log if entry["type"] == "call"]
    if not calls:
        st.write("Nothing was sent to the model yet.")
    for number, call in enumerate(calls, 1):
        title = f"{number}. {call['name']}"
        if call["name"] == "decision":
            title += ": " + action_of(call["reply"])
        with st.expander(f"{title} ({call['tokens']} of {llm.CONTEXT} tokens)"):
            # plain text, so markdown does not change anything
            for message in call["messages"]:
                st.text(message["role"] + ":\n" + message["content"])
            st.text("model replied:\n" + call["reply"])


def action_of(reply):
    try:
        return json.loads(reply)["action"]
    except (json.JSONDecodeError, KeyError):
        return "broken JSON"


def show_storage(history):
    st.header("Long-Term Storage")
    facts = memory.all_facts()
    in_use = [fact for fact in facts if not fact["replaced"]]
    replaced = [fact for fact in facts if fact["replaced"]]
    st.write(f"{len(in_use)} facts in use, {len(replaced)} replaced")

    st.subheader("Facts in use")
    if in_use:
        st.dataframe([{"id": f["id"], "fact": f["text"], "saved": f["date"]} for f in in_use], hide_index=True)
    else:
        st.write("none")

    st.subheader("Replaced facts (the bot does not use them)")
    if replaced:
        st.dataframe([{"id": f["id"], "fact": f["text"], "replaced by": f["replaced_by"], "saved": f["date"]} for f in replaced], hide_index=True)
    else:
        st.write("none")

    st.subheader("Search the memory")
    # the last question by default
    last = ""
    for message in history:
        if message["role"] == "user":
            last = message["content"]
    query = st.text_input("Query", last)
    if query and in_use:
        rows = []
        for number, fact in enumerate(memory.find(query, len(in_use))):
            rows.append({
                "distance": round(fact["distance"], 2),
                "fact": fact["text"],
                "used": "yes" if number < 5 else "",
            })
        st.write("The bot takes the 5 closest facts. A smaller distance means a closer meaning.")
        st.dataframe(rows, hide_index=True)
        st.bar_chart(rows, x="fact", y="distance", horizontal=True, sort=False)


def show_monologue(log):
    st.header("Internal Monologue")
    lines = []
    for entry in log:
        if entry["type"] == "search":
            lines.append(f'Searched the memory for "{entry["query"]}":')
            for fact in entry["found"]:
                lines.append(f"  {fact['distance']:.2f}  {fact['text']}")
            if not entry["found"]:
                lines.append("  the memory is empty")
        if entry["type"] == "step":
            decision = entry["decision"]
            details = {k: v for k, v in decision.items() if k not in ["thought", "action"]}
            lines.append("Thinking: " + decision["thought"])
            if details:
                lines.append(f"Action: {decision['action']} {json.dumps(details)}")
            else:
                lines.append("Action: " + decision["action"])
            if entry["result"] is not None:
                lines.append("Observation: " + short(entry["result"]))
        if entry["type"] == "saved":
            lines.append("Saved to the memory: " + entry["text"])
        if entry["type"] == "call" and entry["name"] == "answer":
            lines.append("Answer: " + entry["reply"])
        if entry["type"] == "memory":
            lines.append("Remembering: " + entry["thought"])
            for fact in entry["dropped"]:
                lines.append("  not saved, no words from the message: " + fact)
            for c in entry["compared"]:
                lines.append(f'  compared with "{c["old"]}" ({c["distance"]:.2f}): {c["answer"]}. {c["thought"]}')
            for fact in entry["saved"]:
                lines.append("  saved: " + fact)
            if not entry["saved"]:
                lines.append("  nothing to save")
        if entry["type"] == "done":
            answer = "yes, the code marks it as done" if entry["done"] else "no"
            lines.append(f"Is my task {entry['task']['id']} done? {answer}. {entry['thought']}")
        if entry["type"] == "todo":
            if entry["start"]:
                lines.append("Checking the to-do list on startup:")
            else:
                lines.append("Checking the to-do list after a task update:")
            for task in entry["user_tasks"]:
                lines.append("  remind the user: " + task)
            if entry["bot_task"]:
                lines.append(f"  offer my task {entry['bot_task']['id']}: {entry['bot_task']['text']}")
            if not entry["template"]:
                lines.append("  nothing to say")
            elif entry["good"]:
                lines.append("  the model rewrote the message, the check passed: " + short(entry["written"]))
            else:
                lines.append("  the model's message did not pass the check: " + short(entry["written"]))
                lines.append("  the template is shown: " + entry["template"])

    if lines:
        st.text("\n".join(lines))
    else:
        st.write("No question yet.")


def short(text):
    # the whole result is in Working Memory
    text = " ".join(text.split())
    if len(text) > 300:
        text = text[:300] + "..."
    return text
