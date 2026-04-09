import os
import requests
import streamlit as st

st.set_page_config(page_title="减肥智能体（前端）", layout="centered")

API_BASE_URL = os.environ.get("API_BASE_URL", "https://ai-agent-hzj0.onrender.com").rstrip("/")

st.title("减肥智能体（Streamlit）")
st.caption(f"后端：{API_BASE_URL}")

if "chat_log" not in st.session_state:
    st.session_state.chat_log = []

for item in st.session_state.chat_log:
    with st.chat_message(item["role"]):
        st.markdown(item["content"])

user_input = st.chat_input("输入你的问题…")
if user_input:
    st.session_state.chat_log.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    try:
        r = requests.post(
            f"{API_BASE_URL}/chat",
            json={"message": user_input},
            timeout=90,
        )
        r.raise_for_status()
        data = r.json() if r.text else {}
        reply = data.get("response") or data.get("answer") or ""
        if not reply:
            reply = f"后端返回异常：{data}"
    except Exception as e:
        reply = f"请求失败：{e}"

    st.session_state.chat_log.append({"role": "assistant", "content": reply})
    with st.chat_message("assistant"):
        st.markdown(reply)