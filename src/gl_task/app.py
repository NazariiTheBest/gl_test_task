import streamlit as st

from gl_task.data.memory import check_model
from gl_task.logic.llm import check_ollama
from gl_task.ui.chat import show_chat
from gl_task.ui.hood import show_hood
from gl_task.ui.sidebar import show_sidebar

settings = show_sidebar()


def chat_page():
    show_chat(settings)


problem = check_ollama()
if not problem:
    # the first time the model for the memory is downloaded
    with st.spinner("Loading memory..."):
        problem = check_model()

if problem:
    st.error(problem)
    st.button("Try again")
else:
    # two pages, the settings in the sidebar are the same for both
    page = st.navigation([
        st.Page(chat_page, title="Chat"),
        st.Page(show_hood, title="Under the Hood", url_path="under_the_hood"),
    ])
    page.run()
