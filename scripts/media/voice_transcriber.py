import os
import json
from pathlib import Path
import sys
from faster_whisper import WhisperModel

os.environ["OLLAMA_MODELS"] = r"D:\AppData\ollama models"
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"

# 支持命令行传参
if len(sys.argv) > 1:
    AUDIO_FOLDER = sys.argv[1]
else:
    AUDIO_FOLDER = r"D:\wechat-relationship-ai-draft\data\voices"   # ← 修改默认路径

WHISPER_MODEL = "large-v3-turbo"   # 推荐：速度快、效果好
OUTPUT_JSON = Path(AUDIO_FOLDER).parent / "voice_transcriptions.jsonl"


def initialize_output_file() -> None:
    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_JSON, "w", encoding="utf-8"):
        pass


def append_transcription(filename: str, text: str) -> None:
    record = {
        "filename": filename,
        "text": text,
    }
    with open(OUTPUT_JSON, "a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")

def transcribe_audio(audio_path: str, model) -> dict[str, object]:
    try:
        segments, info = model.transcribe(
            str(audio_path),
            beam_size=5,
            language="zh",
            vad_filter=True
        )
        text = " ".join([segment.text for segment in segments]).strip()
        duration = info.duration
        print(f"✅ 语音 {Path(audio_path).name} 转录完成 ({duration:.1f}秒)")
        return {
            "text": text,
            "duration": duration,
        }
    except Exception as e:
        print(f"❌ 语音 {Path(audio_path).name} 转录失败: {e}")
        return {
            "text": "[语音转录失败]",
            "error": str(e),
        }

def batch_transcribe_audios():
    print("=== 开始批量处理语音 ===")
    if not os.path.exists(AUDIO_FOLDER):
        print(f"文件夹不存在: {AUDIO_FOLDER}")
        return

    audio_files = sorted([f for f in os.listdir(AUDIO_FOLDER) if f.lower().endswith(('.amr', '.silk', '.mp3', '.wav', '.m4a'))])

    print(f"正在加载 Faster-Whisper 模型: {WHISPER_MODEL} ...")
    model = WhisperModel(
        WHISPER_MODEL,
        device="cpu",           # ← 改成 CPU
        compute_type="int8"     # CPU 上推荐 int8，速度更快
        # device="cuda",
        # compute_type="float16"
    )
    print("模型加载完成\n")

    initialize_output_file()

    for filename in audio_files:
        full_path = os.path.join(AUDIO_FOLDER, filename)
        print(f"\n处理语音: {filename}")
        result = transcribe_audio(full_path, model)
        append_transcription(filename, result["text"])

    print(f"\n=== 语音处理完成！结果已写入: {OUTPUT_JSON} ===")

if __name__ == "__main__":
    batch_transcribe_audios()