import ssl
ssl._create_default_https_context = ssl._create_unverified_context
import os
from typing import List
import glob
from langchain_community.vectorstores import Chroma
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.embeddings import Embeddings
from dashscope import TextEmbedding
from app.config import OPENAI_API_KEY
from langchain_classic.retrievers import ContextualCompressionRetriever
from langchain_community.document_compressors import DashScopeRerank
PERSIST_DIR = "./chroma_db"

# ---------- 自定义 Embeddings 类，使用 dashscope 原生 SDK ----------
class DashScopeEmbeddings(Embeddings):
    # 初始化时需要提供 API 密钥和模型名称
    # 默认使用 text-embedding-v3 模型
    def __init__(self, api_key: str, model: str = "text-embedding-v3"):
        self.api_key = api_key
        self.model = model
    
    # 批量嵌入文档
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """批量嵌入文档"""
        # 初始化结果列表
        results = []
        # 每批最多 25 条（API 限制）
        for i in range(0, len(texts), 25):
            # 每批最多 25 条（API 限制）
            batch = texts[i:i+25]
            # 调用 TextEmbedding 模型，获取嵌入向量
            resp = TextEmbedding.call(
                model=self.model,
                input=batch,
                api_key=self.api_key
            )
            # 检查响应状态码是否为 200
            if resp.status_code == 200:
                # 提取嵌入向量并添加到结果列表
                # 每个文本块的嵌入向量都是一个列表，包含 1536 个浮点数
                for emb in resp.output['embeddings']:
                    results.append(emb['embedding'])
            else:
                raise Exception(f"Embedding 失败: {resp.message}")
        return results

    # 嵌入单个查询
    def embed_query(self, text: str) -> List[float]:
        """嵌入单个查询"""
        # 调用 TextEmbedding 模型，获取嵌入向量
        resp = TextEmbedding.call(
            model=self.model,
            input=[text],
            api_key=self.api_key
        )
        # 检查响应状态码是否为 200
        if resp.status_code == 200:
            # 提取嵌入向量并返回
            # 每个查询的嵌入向量都是一个列表，包含 1536 个浮点数
            return resp.output['embeddings'][0]['embedding']
        else:
            # 如果响应状态码不是 200，抛出异常
            raise Exception(f"Embedding 失败: {resp.message}")

# ---------- 文档加载与分割 ----------
def load_and_split_markdown(file_path: str):
    """加载单个 .md 文件并进行文本分割"""
    # 加载文件内容
    loader = TextLoader(file_path, encoding="utf-8")
    docs = loader.load()
    # 文本分割器
    # 每个文本块的大小为 1000 个字符，重叠 100 个字符
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=100,
    )
    # 对文档进行分割
    return text_splitter.split_documents(docs)

# ---------- 构建检索器 ----------
def build_retriever():
    """构建检索器，如果已有向量库则直接加载，否则从 data/ 目录下的 .md 文件创建新库"""
    if not os.path.exists(PERSIST_DIR):
        # 检查 data/ 目录是否存在
        md_files = glob.glob("data/*.md")
        # 检查 data/ 目录下是否有 .md 文件
        if not md_files:
            print("警告：data 目录下没有 .md 文件，无法构建知识库。检索器返回 None。")
            return None

        # 加载并分割所有 .md 文件
        # 初始化空列表，用于存储所有文档
        all_docs = []
        for file_path in md_files:
            print(f"正在加载: {file_path}")
            # 加载并分割当前文件
            all_docs.extend(load_and_split_markdown(file_path))

        # 检查所有文档是否为空
        if not all_docs:
            print("警告：所有 .md 文件内容为空，无法构建知识库。检索器返回 None。")
            return None

        # 使用自定义的 DashScopeEmbeddings 类，创建向量数据库
        # 每个文档的嵌入向量都是一个列表，包含 1536 个浮点数
        embeddings = DashScopeEmbeddings(
            api_key=OPENAI_API_KEY,
            model="text-embedding-v3"
        )
        # 创建向量数据库
        vectorstore = Chroma.from_documents(
            documents=all_docs,
            collection_name="rag_markdown",
            embedding=embeddings,
            persist_directory=PERSIST_DIR,
        )
        # 保存向量数据库到磁盘
        vectorstore.persist()
        print(f"知识库构建完成并保存到 {PERSIST_DIR}")

    else:
        # 直接加载已有向量库（必须使用相同的 embedding 配置）
        embeddings = DashScopeEmbeddings(
            api_key=OPENAI_API_KEY,
            model="text-embedding-v3"
        )
        # 加载向量数据库
        vectorstore = Chroma(
            persist_directory=PERSIST_DIR,
            embedding_function=embeddings,
        )
        print(f"知识库加载完成，已存在 {PERSIST_DIR}")
        
    # 构建检索器
    # 每个查询返回 3 个最相关的文档

    # 粗召回：多取候选
    RETRIEVE_K = 20 # 15-30之间去试
    # 精召回：根据用户问题的上下文重新排序文档
    FINAL_TOP_N = 3 # 最后给工具/模型 3条

    # 基础召回器
    # 从向量数据库中检索 RETRIEVE_K 个文档
    base_retriever = vectorstore.as_retriever(search_kwargs={"k": RETRIEVE_K})

    # 上下文压缩器（DashScope TextReRank）
    # 注意：langchain 的 DashScopeRerank 在 model_validator 里用 get_from_dict_or_env
    # 只认键名 dashscope_api_key 或环境变量 DASHSCOPE_API_KEY，不认 api_key 别名；
    # 若传入 api_key= 会与 validator 写入的 dashscope_api_key 冲突，触发 extra_forbid。
    if OPENAI_API_KEY:
        os.environ.setdefault("DASHSCOPE_API_KEY", OPENAI_API_KEY)
    compressor = DashScopeRerank(top_n=FINAL_TOP_N)

    # 构建最终的检索器（参数名必须是 base_compressor / base_retriever）
    retriever = ContextualCompressionRetriever(
        base_retriever=base_retriever,
        base_compressor=compressor,
    )

    # 返回构建好的检索器
    return retriever