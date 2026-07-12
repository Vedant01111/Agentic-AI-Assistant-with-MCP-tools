"""
Streamlit chat UI for the agentic assistant.

Run with:
    streamlit run app.py
"""

import asyncio
import uuid

import streamlit as st

from agent.orchestrator import run_turn

st.set_page_config(page_title="Agentic AI assistant", page_icon="🤖")
st.title("Agentic AI assistant")
st.caption("A LangGraph agent with filesystem and web-search tools, connected via MCP.")

# Give each browser session its own thread_id so conversation memory doesn't
# leak across users.
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

user_input = st.chat_input("Ask me anything, or ask me to search the web / read-write a file...")

if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            response = asyncio.run(run_turn(user_input, thread_id=st.session_state.thread_id))
        st.markdown(response)

    st.session_state.messages.append({"role": "assistant", "content": response})

with st.sidebar:
    st.subheader("Try asking")
    st.markdown(
        "- \"Search the web for the latest LangGraph release notes\"\n"
        "- \"Write a file called notes.txt with a 3-line summary of MCP\"\n"
        "- \"List the files in the sandbox, then read notes.txt back to me\"\n"
    )
    if st.button("Clear conversation"):
        st.session_state.messages = []
        st.session_state.thread_id = str(uuid.uuid4())
        st.rerun()
