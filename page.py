import json
import os
import time
import uuid
import base64
import requests
import streamlit as st
from sseclient import SSEClient

st.set_page_config(page_title="减肥智能体控制台", layout="wide")

API_BASE = os.environ.get("API_BASE_URL", "https://ai-agent-hzj0.onrender.com")
DEFAULT_BASE_URL = API_BASE.rstrip("/")

def gen_thread_id() -> str:
    return f"u_{int(time.time())}_{uuid.uuid4().hex[:8]}"

def post_json(base_url: str, path: str, payload: dict, timeout: int = 60):
    r = requests.post(f"{base_url}{path}", json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json()

def image_to_base64(image_file) -> str:
    """将上传的图片文件转为 Base64 字符串（不含 data:image 前缀）"""
    return base64.b64encode(image_file.read()).decode("utf-8")

# ====== 状态初始化 ======
if "base_url" not in st.session_state:
    st.session_state.base_url = DEFAULT_BASE_URL
if "thread_id" not in st.session_state:
    st.session_state.thread_id = "user3"
if "chat_log" not in st.session_state:
    st.session_state.chat_log = []
if "pending_image" not in st.session_state:
    st.session_state.pending_image = None
if "pending_image_preview" not in st.session_state:
    st.session_state.pending_image_preview = None
if "is_processing" not in st.session_state:
    st.session_state.is_processing = False
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0   # 用于重置图片上传组件

# ====== 侧边栏 ======
with st.sidebar:
    st.header("连接配置")
    st.session_state.base_url = st.text_input("后端 Base URL", st.session_state.base_url)
    st.divider()
    st.header("会话/用户（thread_id）")
    c1, c2 = st.columns(2)
    with c1:
        st.session_state.thread_id = st.text_input("thread_id", st.session_state.thread_id)
    with c2:
        if st.button("生成新 thread_id"):
            st.session_state.thread_id = gen_thread_id()
            st.session_state.chat_log = []
            # 重置图片相关状态
            st.session_state.pending_image = None
            st.session_state.pending_image_preview = None
            st.session_state.uploader_key += 1
    st.caption("说明：后端使用 thread_id 区分会话，用户数据存储在 SQLite 中。")

st.title("减肥智能体功能面板（Streamlit）")

col_left, col_right = st.columns([2, 1], gap="large")

# ====== 左侧：聊天 ======
with col_left:
    st.subheader("1) 对话（/chat）")
    
    # 显示聊天记录
    for item in st.session_state.chat_log:
        with st.chat_message(item["role"]):
            st.markdown(item["content"])
    
    # ---------- 图片上传区域（使用动态 key 防止重复）----------
    st.markdown("**📷 上传图片（可选）**")
    col_img1, col_img2 = st.columns([3, 1])
    with col_img1:
        uploaded_file = st.file_uploader(
            "选择图片",
            type=["jpg", "jpeg", "png"],
            label_visibility="collapsed",
            key=f"image_uploader_{st.session_state.uploader_key}"  # 动态 key
        )
    with col_img2:
        if st.button("清除图片"):
            st.session_state.pending_image = None
            st.session_state.pending_image_preview = None
            st.session_state.uploader_key += 1  # 重置上传组件
            st.rerun()
    
    if uploaded_file is not None:
        if st.session_state.pending_image != uploaded_file:
            st.session_state.pending_image = uploaded_file
            st.session_state.pending_image_preview = uploaded_file.getvalue()
        if st.session_state.pending_image_preview:
            st.image(st.session_state.pending_image_preview, width=150)
    elif st.session_state.pending_image is not None:
        if st.session_state.pending_image_preview:
            st.image(st.session_state.pending_image_preview, width=150)
    
    # ---------- 聊天输入框 ----------
    if st.session_state.is_processing:
        st.info("⏳ 上一请求处理中，请稍候...")
    user_text = st.chat_input("输入你的问题（例如：我叫哲，身高188，体重80，帮我记入档案）")
    
    # 发送消息（文本或图片）- 仅当没有正在处理的请求时才执行
    if (user_text or st.session_state.pending_image is not None) and not st.session_state.is_processing:
        st.session_state.is_processing = True
        
        display_text = user_text if user_text else "[图片]"
        st.session_state.chat_log.append({"role": "user", "content": display_text})
        with st.chat_message("user"):
            st.markdown(display_text)
            if st.session_state.pending_image_preview:
                st.image(st.session_state.pending_image_preview, width=150)
        
        payload = {
            "query": user_text if user_text else "",
            "thread_id": st.session_state.thread_id
        }
        if st.session_state.pending_image is not None:
            base64_str = image_to_base64(st.session_state.pending_image)
            payload["image_data"] = base64_str
        
        try:
            res = post_json(st.session_state.base_url.rstrip("/"), "/chat", payload, timeout=90)
            answer = res.get("answer", "")
        except Exception as e:
            answer = f"请求失败：{e}"
        
        st.session_state.chat_log.append({"role": "assistant", "content": answer})
        with st.chat_message("assistant"):
            st.markdown(answer)
        
        # 清除图片状态并重置上传组件
        st.session_state.pending_image = None
        st.session_state.pending_image_preview = None
        st.session_state.uploader_key += 1   # 强制刷新 file_uploader
        st.session_state.is_processing = False
        st.rerun()
    
    # 流式对话
    st.divider()
    st.subheader("2) 流式对话（/chat/stream）")
    stream_text = st.text_input("流式输入", value="给我一份今天的减脂建议，简单可执行。")
    if st.button("开始流式"):
        payload = {"query": stream_text, "thread_id": st.session_state.thread_id}
        url = f"{st.session_state.base_url.rstrip('/')}/chat/stream"
        placeholder = st.empty()
        buf = ""
        try:
            resp = requests.post(url, json=payload, stream=True, timeout=120)
            resp.raise_for_status()
            client = SSEClient(resp)
            for event in client.events():
                if not event.data:
                    continue
                try:
                    obj = json.loads(event.data)
                except Exception:
                    continue
                if obj.get("error"):
                    buf += f"\n\n[ERROR] {obj['error']}"
                    placeholder.markdown(buf)
                    break
                if obj.get("done"):
                    placeholder.markdown(buf)
                    break
                token = obj.get("token")
                if token:
                    buf += str(token)
                    placeholder.markdown(buf)
        except Exception as e:
            st.error(f"流式请求失败：{e}")

# ====== 右侧：简单信息 + 打卡提醒 ======
with col_right:
    st.subheader("3) 使用说明")
    st.markdown(
        """
        - 发送消息与智能体对话。
        - 支持记录档案、饮食、打卡。
        - **图片分析**：点击“选择图片”上传食物照片，然后输入问题（或直接发送），AI 会分析热量和食物成分。
        - 数据存储在后端 SQLite 数据库中。
        - 输入“我叫什么”可查看当前 thread_id 对应的昵称。
        """
    )

    st.divider()
    st.subheader("🔔 打卡提醒")
    if st.button("检查今日打卡"):
        try:
            res = post_json(
                st.session_state.base_url.rstrip("/"),
                "/chat",
                {"query": "我今天打卡了吗？", "thread_id": st.session_state.thread_id},
                timeout=30
            )
            answer = res.get("answer", "")
            if "NOT_DONE" in answer or "尚未打卡" in answer:
                st.warning(f"⚠️ {answer}")
            elif "DONE" in answer or "已打卡" in answer:
                st.success(f"✅ {answer}")
            else:
                st.info(answer)
        except Exception as e:
            st.error(f"检查失败：{e}")