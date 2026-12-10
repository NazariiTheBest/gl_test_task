import streamlit as st

from gl_task.data.todo import load_tasks
from gl_task.logic import agent, proactive


def show_chat(settings):
    st.title("Chat")

    if "history" not in st.session_state:
        st.session_state.history = []
    # steps of the answer that is being made right now
    if "steps" not in st.session_state:
        st.session_state.steps = []
    # what the bot did for the last question, for the Under the Hood page
    if "log" not in st.session_state:
        st.session_state.log = []
    # the task the bot offered to do and all the tasks it offered in this session,
    # each task is offered only once
    if "offer" not in st.session_state:
        st.session_state.offer = None
        st.session_state.offered = []
    history = st.session_state.history

    # the field is blocked while the bot is working, so a new message cannot interrupt it
    text = st.chat_input("Message", submit_mode="disable")
    if text:
        history.append({
            "role": "user",
            "content": text,
        })
        st.session_state.log = []
    
    left, right = st.columns([3, 1])
    with right:
        board = st.empty()
    show_board(board)

    with left:
        for message in history:
            name = "You" if message["role"] == "user" else "Bot"
            st.write(f"**{name}:** {message['content']}")

        # a new chat, the bot looks at the to-do list and may write first
        if not history and "checked" not in st.session_state:
            show_start(settings, history)

        # if the last message is from the user, the bot has to answer it,
        # so nothing is lost when the answer fails or is interrupted
        if history and history[-1]["role"] == "user":
            show_answer(settings, history, board)


def show_board(board):
    tasks = load_tasks()
    text = ""
    for task in tasks:
        if not task["done"]:
            text += f"{task['id']}. {task['text']} ({task['who']})\n"
    if not text:
        text = "nothing to do\n"

    done = [task for task in tasks if task["done"]]
    if done:
        text += "\nDone:\n"
        for task in done:
            text += f"{task['id']}. {task['text']}\n"

    with board.container():
        st.subheader("To-Do")
        st.text(text)


def show_start(settings, history):
    bot = st.empty()
    bot.write("**Bot:** _checking the to-do list..._")
    try:
        text, offer = proactive.check_tasks(settings, True, st.session_state.offered, st.session_state.log)
    except ConnectionError:
        st.error("Ollama does not answer")
        st.button("Try again")
        return

    st.session_state.checked = True
    if text:
        history.append({
            "role": "assistant",
            "content": text,
        })
        keep_offer(offer)
        bot.write(f"**Bot:** {text}")
    else:
        # nothing on the list, the chat stays empty
        bot.empty()


def show_answer(settings, history, board):
    steps = st.session_state.steps
    log = st.session_state.log
    bot = st.empty()
    bot.write("**Bot:** ...")
    try:
        facts = agent.recall(history, log)
        for event, decision in agent.run(settings, history, steps, facts, log):
            if event == "doing":
                bot.write(f"**Bot:** _{doing(decision)}..._")
            else:
                show_board(board)

        answer = ""
        for part in agent.answer(settings, history, steps, facts, log):
            answer += part
            bot.write(f"**Bot:** {answer}")

        # the offered task is closed if it is done now,
        # after a task update the bot offers its next task in the same message
        bot.write(f"**Bot:** {answer}\n\n_checking the to-do list..._")
        more, offer = proactive.after_answer(settings, steps, st.session_state.offer, st.session_state.offered, log)
        show_board(board)
        if more:
            answer += "\n\n" + more

        # the answer goes to the history only after this,
        # so if the page is interrupted, the bot answers and remembers again
        bot.write(f"**Bot:** {answer}\n\n_remembering..._")
        agent.remember(history, log)

        history.append({
            "role": "assistant",
            "content": answer
        })
        keep_offer(offer)
        steps.clear()
        bot.write(f"**Bot:** {answer}")
    except ConnectionError:
        st.error("Ollama does not answer")
        st.button("Try again")


def keep_offer(offer):
    st.session_state.offer = offer
    if offer and offer not in st.session_state.offered:
        st.session_state.offered.append(offer)


def doing(decision):
    if decision["action"] == "search":
        return "searching: " + decision["query"]
    if decision["action"] == "weather":
        return "checking the weather in " + decision["city"]
    if decision["action"] == "add_task":
        return "adding a task: " + decision["text"]
    if decision["action"] == "complete_task":
        return f"marking task {decision['task_id']} as done"
    return "reading the to-do list"
