import asyncio
from langchain_core.messages import HumanMessage
from app.agent import llm, tools

async def test():
    llm_with_tools = llm.bind_tools(tools)
    response = await llm_with_tools.ainvoke([HumanMessage(content="我叫张三，身高175")])
    print("回复：", response.content)
    print("工具调用：", response.tool_calls)

asyncio.run(test())