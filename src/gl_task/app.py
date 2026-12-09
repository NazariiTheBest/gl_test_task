import streamlit as st

from gl_task.logic.llm import check_ollama
from gl_task.ui.chat import show_chat
from gl_task.ui.sidebar import show_sidebar

settings = show_sidebar()

problem = check_ollama()
if problem:
    st.error(problem)
    st.button("Try again")
else:
    show_chat(settings)
