import os
import torch
from transformers import pipeline
import ollama

# ================== 你的设置 ==================
os.environ["OLLAMA_MODELS"] = r"D:\AppData\ollama models"

# Whisper 模型（你原来的）
WHISPER_MODEL = "karanchopda333/whisper"     # 如果你确定已下载好就用这个
# WHISPER_MODEL = "openai/whisper-large-v3-turbo"   # 推荐备用
"""
VISION_MODEL = "qwen2.5vl:7b"
# =============================================

print("正在测试模型加载...\n")

# 测试 1: Qwen2.5-VL (Ollama)
print("1. 测试 Qwen2.5-VL...")
try:
    response = ollama.chat(
        model=VISION_MODEL,
        messages=[{
            'role': 'user',
            'content': '测试：简单回复 "Qwen2.5-VL 加载成功"',
        }]
    )
    print("✅ Qwen2.5-VL 加载成功！回复：", response['message']['content'])
except Exception as e:
    print("❌ Qwen2.5-VL 加载失败:", e)
"""
# 测试 2: Whisper
print("\n2. 测试 Whisper...")
try:
    pipe = pipeline(
        "automatic-speech-recognition",
        model=WHISPER_MODEL,
        device=0 if torch.cuda.is_available() else "cpu",           # 有显卡就用 GPU
        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
        trust_remote_code=True   # 部分自定义模型需要
    )
    print(f"✅ {WHISPER_MODEL} 加载成功！")
    print(f"   使用设备: {'GPU' if torch.cuda.is_available() else 'CPU'}")
except Exception as e:
    print("❌ Whisper 加载失败:", e)

print("\n测试结束")