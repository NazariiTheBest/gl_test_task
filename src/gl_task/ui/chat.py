import streamlit as st


def show_chat(settings):
    st.title("Chat")

    if "history" not in st.session_state:
        st.session_state.history = []
    history = st.session_state.history

    text = st.chat_input("Message")
    if text:
        history.append({
            "role": "user",
            "content": text,
        })

    for message in history:
        name = "You" if message["role"] == "user" else "Bot"
        st.write(f"**{name}:** {message['content']}")

    # if the last message is from the user, the bot has to answer it,
    # so nothing is lost when the answer fails or is interrupted
    if history and history[-1]["role"] == "user":
        pass


def show_answer(settings, history):
    bot = st.empty()
    bot.write("**Bot:** ...")
    answer = ""
    try:
        pass
    except ConnectionError:
        pass