# # 测试/test_vision.py
# import sys
# import os
# sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# import asyncio
# import base64
# from pathlib import Path
# from app.tools import estimate_calories_from_image

# async def main():
#     # 改成你电脑上真实存在的图片路径
#     image_path = "./沙拉.jpg"   # 请替换
    
#     if not Path(image_path).exists():
#         print(f"图片不存在: {image_path}")
#         return
    
#     with open(image_path, "rb") as f:
#         b64_str = base64.b64encode(f.read()).decode("utf-8")
    
#     print("正在分析图片...")
#     result = await estimate_calories_from_image.ainvoke({"image_data": b64_str})
#     print("结果：", result)

# if __name__ == "__main__":
#     asyncio.run(main())