from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Any, Optional
from app.models import Query, Answer
from app.agent import llm, tools, system_prompt
from langgraph.prebuilt import create_react_agent
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
import aiosqlite
import json
import asyncio
import os
from app.user_db import init_db, load_document, today_str
from app.tools import estimate_calories_from_image

request_semaphore = asyncio.Semaphore(10)

async def init_checkpointer():
    db_dir = "./SQLite"
    os.makedirs(db_dir, exist_ok=True)
    db_path = os.path.join(db_dir, "conversations.db")
    conn = await aiosqlite.connect(db_path, check_same_thread=False)
    return AsyncSqliteSaver(conn)

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("正在初始化持久化记忆（SQLite checkpoint）...")
    checkpointer = await init_checkpointer()
    print("正在初始化用户业务数据库（SQLite）...")
    await init_db()

    llm_with_tools = llm.bind_tools(tools)
    app.state.agent_executor = create_react_agent(
        model=llm_with_tools,
        tools=tools,
        prompt=system_prompt,
        checkpointer=checkpointer
    )
    print("已注册的工具：", [tool.name for tool in tools])
    print("Agent Executor 已创建")
    yield
    print("正在关闭...")

async def build_dynamic_context(thread_id: str) -> str:
    try:
        doc = await load_document(thread_id)
    except Exception as e:
        print(f"[WARN] 加载用户文档失败: {e}")
        return ""

    profile = doc.get("profile", {})
    meals = doc.get("meals", [])
    check_ins = doc.get("check_ins", [])
    today = today_str()
    today_meals = [m for m in meals if m.get("date") == today]
    today_check_ins = [c for c in check_ins if c.get("date") == today]

    context_parts = []
    if profile and any(profile.values()):
        profile_text = (
            f"【用户档案】昵称: {profile.get('nickname', '未设置')} | "
            f"身高: {profile.get('height_cm', '未知')}cm | "
            f"体重: {profile.get('weight_kg', '未知')}kg | "
            f"年龄: {profile.get('age', '未知')} | "
            f"性别: {profile.get('gender', '未知')} | "
            f"活动水平: {profile.get('activity_level', '未知')}"
        )
        context_parts.append(profile_text)

    if today_meals:
        total_cal = sum(m.get('calories_kcal', 0) for m in today_meals)
        context_parts.append(f"【今日已记录饮食】共 {len(today_meals)} 餐，合计 {total_cal:.0f} 千卡。")
    else:
        context_parts.append("【今日尚未记录任何饮食】")

    if today_check_ins:
        context_parts.append(f"【今日已打卡】{len(today_check_ins)} 次。")
    else:
        context_parts.append("【今日尚未打卡】")

    return "\n".join(context_parts)

app = FastAPI(title="减肥助手", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {"message": "Hello World"}

class ChatMessageRequest(BaseModel):
    message: str
    thread_id: Optional[str] = None
    image_data: Optional[str] = None

class ChatMessageResponse(BaseModel):
    response: str
    answer: str

def _format_image_analysis(raw_result: str) -> str:
    try:
        data = json.loads(raw_result)
        items = "、".join(data.get("food_items", []))
        calories = data.get("estimated_calories", "未知")
        analysis = data.get("analysis", "")
        return f"识别到食物：{items}\n预估热量：{calories}\n分析：{analysis}"
    except:
        return raw_result

@app.post("/chat", response_model=ChatMessageResponse)
async def chat(payload: Any, request: Request):
    # 兼容两种请求体：
    # 1) {"message": "..."}  (前端部署用)
    # 2) {"query": "...", "thread_id": "...", "image_data": "..."} (旧版)
    if isinstance(payload, dict) and ("message" in payload or "query" in payload or "image_data" in payload):
        message = payload.get("message") or payload.get("query") or ""
        thread_id = payload.get("thread_id")
        image_data = payload.get("image_data")
    else:
        # 兜底尝试用 Query（避免 FastAPI 解析差异）
        try:
            q = Query.model_validate(payload)
            message = q.query or ""
            thread_id = q.thread_id
            image_data = q.image_data
        except Exception:
            message = ""
            thread_id = None
            image_data = None

    thread_id = thread_id or "default_thread"
    query = message
    print(f"[REQ] thread_id={thread_id}, query={query[:50] if query else ''}")
    async with request_semaphore:
        agent_executor = request.app.state.agent_executor
        config = {"configurable": {"thread_id": thread_id}}

        # 处理图片分析
        image_analysis_text = None
        if image_data:
            try:
                # 关键修正：使用 .ainvoke() 并传入字典参数
                raw_result = await estimate_calories_from_image.ainvoke(
                    {"image_data": image_data, "config": config}
                )
                image_analysis_text = _format_image_analysis(raw_result)
                print(f"[DEBUG] 图片分析结果: {image_analysis_text[:200]}...")
            except Exception as e:
                print(f"[ERROR] 图片分析失败: {e}")
                image_analysis_text = None

        # 构建用户消息
        user_content = []
        if query:
            user_content.append({"type": "text", "text": query})

        if image_analysis_text:
            analysis_msg = f"\n[系统识别结果]：\n{image_analysis_text}"
            if user_content:
                user_content[0]["text"] += analysis_msg
            else:
                user_content.append({"type": "text", "text": analysis_msg})

        if not user_content:
            msg = "请提供问题或图片。"
            return ChatMessageResponse(response=msg, answer=msg)

        # 如果只有图片且没有文字，直接返回分析结果
        if image_analysis_text and not query:
            msg = f"📸 图片分析结果：\n{image_analysis_text}"
            return ChatMessageResponse(response=msg, answer=msg)

        # 注入动态上下文
        dynamic_context = await build_dynamic_context(thread_id)
        enhanced_system_prompt = system_prompt + "\n\n【当前用户实时数据】\n" + dynamic_context

        messages = [
            {"role": "system", "content": enhanced_system_prompt},
            {"role": "user", "content": user_content}
        ]

        try:
            print("[DEBUG] 调用 ainvoke ...")
            result = await asyncio.wait_for(
                agent_executor.ainvoke({"messages": messages}, config=config),
                timeout=30.0
            )
            print("[DEBUG] ainvoke 完成")
            last_msg = result["messages"][-1]
            if hasattr(last_msg, "tool_calls") and last_msg.tool_calls:
                print(f"[DEBUG] tool_calls: {last_msg.tool_calls}")
        except asyncio.TimeoutError:
            print("[ERROR] ainvoke 超时")
            msg = "请求超时，请稍后重试。"
            return ChatMessageResponse(response=msg, answer=msg)
        except Exception as e:
            print(f"[ERROR] ainvoke 异常: {e}")
            import traceback
            traceback.print_exc()
            msg = f"后端处理出错：{e}"
            return ChatMessageResponse(response=msg, answer=msg)

        answer = last_msg.content if isinstance(last_msg.content, str) else str(last_msg.content)
        return ChatMessageResponse(response=answer, answer=answer)

@app.post("/chat/stream")
async def chat_stream(query: Query, request: Request):
    agent_executor = request.app.state.agent_executor
    thread_id = query.thread_id or "default_thread"
    config = {"configurable": {"thread_id": thread_id}}
    user_text = query.query or ""

    dynamic_context = await build_dynamic_context(thread_id)
    enhanced_system_prompt = system_prompt + "\n\n【当前用户实时数据】\n" + dynamic_context

    messages = [
        {"role": "system", "content": enhanced_system_prompt},
        {"role": "user", "content": user_text}
    ]

    async def event_generator():
        async with request_semaphore:
            try:
                async for chunk in asyncio.wait_for(
                    agent_executor.astream(
                        {"messages": messages},
                        stream_mode="messages",
                        config=config,
                    ),
                    timeout=30.0
                ):
                    if chunk and hasattr(chunk[0], "content"):
                        piece = chunk[0].content
                        if piece:
                            yield f"data: {json.dumps({'token': piece})}\n\n"
                            await asyncio.sleep(0.02)
                yield f"data: {json.dumps({'done': True})}\n\n"
                print("流式响应完成")
            except asyncio.TimeoutError:
                yield f"data: {json.dumps({'error': '请求超时'})}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")