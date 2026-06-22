import json
import requests
import csv
import os
from datetime import datetime

# Ollama 本地接口配置
OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "deepseek-r1:14b" # 建议使用 deepseek-r1 的 14b 或 32b 版本，推理能力极强

def query_ollama(system_prompt, user_content):
    """调用本地 Ollama 模型并强制返回 JSON"""
    payload = {
        "model": MODEL_NAME,
        "format": "json",  # 强制 JSON 模式，极其重要
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ],
        "options": {
            "temperature": 0.3, # 分析任务需要较低温度保证稳定性
            "num_ctx": 16384    # 给予充足的上下文窗口（DeepSeek支持大窗口）
        }
    }
    
    response = requests.post(OLLAMA_URL, json=payload)
    if response.status_code == 200:
        return json.loads(response.json()["message"]["content"])
    else:
        raise Exception(f"Ollama 请求失败: {response.text}")

def mock_rag_search(query):
    """
    这里接入你上一条中配置的 ChromaDB 搜索代码
    为了演示，这里返回一个 Mock 的检索结果
    """
    print(f"[系统] 🔍 模型触发 RAG，正在 ChromaDB 中搜索: {query}")
    return "【RAG检索结果】: 在 Session_12 中，UserA 因为 UserB 打游戏不接电话而大吵一架。"

def process_single_session(session_i, sliding_window, current_state):
    """处理单个 Session，包含 RAG 两阶段推理"""
    
    # 【加载 System Prompt】 (即上文设计的那段)
    with open("system_prompt.txt", "r", encoding="utf-8") as f:
        system_prompt = f.read()

    # 【拼接 User Content】: 历史状态 + 滑动窗口 + 当前Session
    user_content = f"""
    === 【当前全局历史信息 (State)】 ===
    {json.dumps(current_state, ensure_ascii=False, indent=2)}
    
    === 【近期语境 (滑动窗口: 最近5个Session)】 ===
    {json.dumps(sliding_window, ensure_ascii=False, indent=2)}
    
    === 【当前要分析的新聊天 (Session_i)】 ===
    {json.dumps(session_i, ensure_ascii=False, indent=2)}
    """

    # 阶段 1: 首次推理
    result_json = query_ollama(system_prompt, user_content)

    # 阶段 2: 检查是否需要 RAG 回调 (举手机制)
    if result_json.get("rag_query"):
        rag_context = mock_rag_search(result_json["rag_query"])
        
        # 携带回忆，进行二次推理
        second_pass_content = user_content + f"\n\n=== 【补充的历史记忆】 ===\n{rag_context}\n\n请结合以上历史记忆，重新给出最详尽的分析结果。本次 rag_query 填 null。"
        result_json = query_ollama(system_prompt, second_pass_content)

    return result_json

def main():
    # 初始化全局状态
    current_state = {
        "high_freq": {},
        "medium_freq": [],
        "low_freq": [],
        "ongoing_events": []
    }
    
    # 模拟数据源 (你应该从你的 30MB 切片文件中读取)
    all_sessions = [
        {"session_id": 1, "text": "早安！今天天气真好", "date": "2023-01-01"},
        # ... 几百个 session ...
    ]
    
    # 准备 CSV 用于情感浓度图表可视化
    csv_filename = "emotion_timeline.csv"
    with open(csv_filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Session_ID", "Date", "UserA_Emotion", "UserB_Emotion", "Vibe"])

    # 主循环
    for i, session in enumerate(all_sessions):
        print(f"正在深度分析 Session {i} ...")
        
        # 获取滑动窗口 (最近 5 个 session 的原文)
        start_idx = max(0, i - 5)
        sliding_window = all_sessions[start_idx:i]
        
        # 执行深度推理
        new_state = process_single_session(session, sliding_window, current_state)
        
        # 1. 增量更新全局状态 (保留所有细节，不要覆盖低频事件)
        current_state["high_freq"] = new_state.get("high_freq", {})
        # 中低频事件持续 Append (因为你说信息量没那么大，越全越好)
        current_state["medium_freq"].extend(new_state.get("medium_freq", []))
        current_state["low_freq"].extend(new_state.get("low_freq", []))
        # ongoing_events 直接覆写为最新状态
        current_state["ongoing_events"] = new_state.get("ongoing_events", [])

        # 2. 抽取高频数据写入 CSV，用于后续画折线图
        high_freq = new_state.get("high_freq", {})
        with open(csv_filename, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                session.get("session_id", i),
                session.get("date", "unknown"),
                high_freq.get("user_A_emotion_score", 50),
                high_freq.get("user_B_emotion_score", 50),
                high_freq.get("interaction_vibe", "")
            ])

        # 3. 每 100 个 Session 做一次 Checkpoint
        if i > 0 and i % 100 == 0:
            ckpt_name = f"checkpoint_session_{i}.json"
            with open(ckpt_name, "w", encoding="utf-8") as f:
                json.dump(current_state, f, ensure_ascii=False, indent=4)
            print(f"✅ 已生成 Checkpoint 存档: {ckpt_name}")

    print("🎉 所有数据处理完毕，您现在可以用 emotion_timeline.csv 生成情感随时间变化的图表了！")

if __name__ == "__main__":
    # main()
    pass