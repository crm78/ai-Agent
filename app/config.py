# app/config.py
import os
from dotenv import load_dotenv

load_dotenv()

# ---------- 通用配置 ----------
# 阿里云/OpenAI 兼容接口（用于普通文本模型，如有需要）
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
BASE_URL = os.getenv("BASE_URL")          # 阿里云或其他兼容接口的地址

# 高德地图 API
AMAP_API_KEY = os.getenv("AMAP_API_KEY")

# ---------- 智谱AI 专用配置 ----------
ZHISHI_API_KEY = os.getenv("ZHISHI_API_KEY")
# 智谱AI 的 base_url 固定，不需要从环境变量读取（除非你想自定义）
ZHISHI_BASE_URL = "https://open.bigmodel.cn/api/paas/v4"

# 检查必需的环境变量
if not ZHISHI_API_KEY:
    raise ValueError("错误：ZHISHI_API_KEY 环境变量未设置，请在 .env 文件中添加")

# 如果希望继续使用阿里云的文本模型（非必须），也需要检查
# 如果你只用智谱AI，可以把下面这些检查注释掉
if not OPENAI_API_KEY:
    print("警告：OPENAI_API_KEY 未设置，文本模型可能无法使用")
if not BASE_URL:
    print("警告：BASE_URL 未设置，文本模型可能无法使用")
if not AMAP_API_KEY:
    raise ValueError("错误：AMAP_API_KEY 环境变量未设置")

# 为了方便，导出常用变量
#    # 让 tools.py 默认使用智谱AI的地址
# 注意：如果你希望 tools.py 使用智谱AI的 key，需要修改 tools.py 中的 api_key 为 ZHISHI_API_KEY
# 我们已经在上面的 tools.py 修改中使用了 ZHISHI_API_KEY