import json
import chromadb
from sentence_transformers import SentenceTransformer

# 1. 加载本地 Embedding 模型 (第一次运行会自动下载，约 1.2GB，完全开源免费)
# BGE-large-zh-v1.5 是目前中文检索最强开源模型之一
print("正在加载 BGE 模型...")
embed_model = SentenceTransformer("BAAI/bge-large-zh-v1.5")

# 2. 初始化本地向量数据库 (运行后会在当前目录生成一个 my_chat_vector_db 文件夹)
client = chromadb.PersistentClient(path="./my_chat_vector_db")
collection = client.get_or_create_collection(name="chat_history")

# 3. 读取你的 JSON 文件
with open("chat_records.json", "r", encoding="utf-8") as f:
    sessions = json.load(f)

# 准备批处理的数据列表
documents = []
metadatas = []
ids = []
embeddings = []

# --- 核心逻辑：带重叠的滑动窗口切分 ---
CHUNK_SIZE = 20  # 每个文本块包含 20 条消息
OVERLAP = 5      # 相邻文本块重叠 5 条消息 (防止上下文断裂)

chunk_counter = 0

print("开始处理 Session 并进行向量化...")
for session in sessions:
    session_id = session["session_id"]
    date = session["date"]
    messages = session["messages"]
    
    # 滑动窗口切分这个 session 的消息
    for i in range(0, len(messages), CHUNK_SIZE - OVERLAP):
        chunk_msgs = messages[i : i + CHUNK_SIZE]
        if not chunk_msgs:
            break
            
        # 将结构化消息拼接成人类可读的字符串
        # 格式如：[10:00] UserA: 醒了吗？
        chunk_text = "\n".join([f"[{m['time']}] {m['sender']}: {m['text']}" for m in chunk_msgs])
        
        # 记录元数据 (非常重要！方便以后按时间轴精准回溯)
        meta = {
            "session_id": session_id,
            "date": date,
            "start_time": chunk_msgs[0]["time"],
            "end_time": chunk_msgs[-1]["time"]
        }
        
        chunk_id = f"chunk_{chunk_counter}"
        
        documents.append(chunk_text)
        metadatas.append(meta)
        ids.append(chunk_id)
        chunk_counter += 1

# 4. 批量将文本转换为向量
print(f"正在将 {len(documents)} 个块转换为向量 (计算密集型，可能需要几十秒)...")
embeddings = embed_model.encode(documents, normalize_embeddings=True).tolist()

# 5. 存入数据库
collection.add(
    ids=ids,
    documents=documents,
    embeddings=embeddings,
    metadatas=metadatas
)
print("恭喜！数据已成功持久化到本地 ChromaDB 中！")