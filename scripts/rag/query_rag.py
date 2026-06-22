import chromadb
from sentence_transformers import SentenceTransformer

embed_model = SentenceTransformer("BAAI/bge-large-zh-v1.5")
client = chromadb.PersistentClient(path="./my_chat_vector_db")
collection = client.get_collection(name="chat_history")

# 你的检索词
query_text = "去三亚旅游的时候发生的争吵"

# ⚠️ BGE 模型的一个官方高阶用法：检索时加上特定的 prompt 会大幅提升召回率
instruction = "为这个句子生成表示以用于检索相关文章："
query_vector = embed_model.encode([instruction + query_text], normalize_embeddings=True).tolist()

# 执行带条件的搜索 (RAG 的灵魂)
results = collection.query(
    query_embeddings=query_vector,
    n_results=3, # 找最相关的 3 个片段
    # 假设当前在分析第 50 个 session，我们只去 50 之前的历史里找！
    where={"session_id": {"$lt": 50}} 
)

print(f"检索结果 (前 3 匹配):")
for i in range(len(results['documents'][0])):
    print(f"--- 匹配片段 {i+1} (来自 Session {results['metadatas'][0][i]['session_id']}) ---")
    print(results['documents'][0][i])
    print("\n")