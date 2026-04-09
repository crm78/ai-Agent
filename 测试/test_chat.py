import base64
import requests
from PIL import Image
import io

def compress_image(image_path, max_size=(1024, 1024), quality=85):
    """压缩图片，返回压缩后的 base64 字符串"""
    with Image.open(image_path) as img:
        img.thumbnail(max_size, Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=quality)
        return base64.b64encode(buffer.getvalue()).decode()

image_path = "沙拉.jpg"
try:
    b64_str = compress_image(image_path)
    print("图片压缩后 Base64 长度:", len(b64_str))
except Exception as e:
    print("图片处理失败:", e)
    exit(1)

try:
    resp = requests.post(
        "http://127.0.0.1:8000/chat",
        json={"query": "分析这张图片里的食物并给出减肥建议", "image_data": b64_str},
        timeout=120   # 延长超时到120秒
    )
    print("状态码:", resp.status_code)
    if resp.status_code == 200:
        print("回答:", resp.json()["answer"])
    else:
        print("错误:", resp.text)
except requests.exceptions.Timeout:
    print("请求超时，服务端处理时间过长")
except Exception as e:
    print("请求异常:", e)