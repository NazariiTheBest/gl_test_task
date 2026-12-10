import streamlit as st

from gl_task.data.memory import check_model
from gl_task.logic.llm import check_ollama
from gl_task.ui.chat import show_chat
from gl_task.ui.sidebar import show_sidebar

settings = show_sidebar()

problem = check_ollama()
if not problem:
    # the first time the model for the memory is downloaded
    with st.spinner("Loading memory..."):
        problem = check_model()

if problem:
    st.error(problem)
    st.button("Try again")
else:
    show_chat(settings)
