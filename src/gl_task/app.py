import streamlit as st

from gl_task.logic.llm import check_ollama


problem = check_ollama()
if problem:
    st.error(problem)
    st.button("Try again")
else:
    pass