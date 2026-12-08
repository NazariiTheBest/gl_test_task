import streamlit as st

from gl_task.data.settings import load_settings, save_settings


def show_sidebar():
    # the file is read only once, so the fields keep what the user types
    if "start" not in st.session_state:
        st.session_state.start = load_settings()
    
    start = st.session_state.start

    st.sidebar.header("Settings")
    settings = {
        "user_name": st.sidebar.text_input("Your name", start["user_name"]),
        "user_info": st.sidebar.text_area("Basic info", start["user_info"]),
        "bot_name": st.sidebar.text_input("Bot name", start["bot_name"]),
        "bot_role": st.sidebar.text_input("Bot role", start["bot_role"]),
        "instructions": st.sidebar.text_area("System instructions", start["instructions"]),
    }

    save_settings(settings)
    return settings
