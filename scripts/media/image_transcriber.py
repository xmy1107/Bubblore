import os
from pathlib import Path
from PIL import Image
import ollama
import time
import sys

os.environ["OLLAMA_MODELS"] = r"D:\AppData\ollama models"

# 支持命令行传参
if len(sys.argv) > 1:
    IMAGE_FOLDER = sys.argv[1]
else:
    IMAGE_FOLDER = r"D:\wechat-relationship-ai-draft\data\images"   # ← 修改默认路径

VISION_MODEL = "qwen2.5vl:7b"

def gif_to_jpg(gif_path: str) -> str:
    jpg_path = str(Path(gif_path).with_suffix('.jpg'))
    try:
        with Image.open(gif_path) as im:
            im = im.convert('RGB')
            im.save(jpg_path, 'JPEG', quality=92)
        print(f"  └─ GIF转JPG: {Path(gif_path).name}")
        return jpg_path
    except:
        return gif_path

def describe_image(image_path: str) -> str:
    try:
        if str(image_path).lower().endswith('.gif'):
            image_path = gif_to_jpg(image_path)

        start = time.time()
        response = ollama.chat(
            model=VISION_MODEL,
            messages=[{
                'role': 'user',
                'content': '用1-2句中文简洁描述图片的内容、人物表情、场景和可能的情感。重点关注关系相关信息（如撒娇、浪漫、生气、温馨等）。',
                'images': [str(image_path)]
            }],
            options={"keep_alive": "30m"}
        )
        desc = response['message']['content'].strip()
        print(f"✅ 图片 {Path(image_path).name} 描述完成 ({time.time()-start:.1f}s)：{desc[:120]}{'...' if len(desc)>120 else ''}")
        return desc
    except Exception as e:
        print(f"❌ 图片 {Path(image_path).name} 描述失败: {e}")
        return f"[图片描述失败]"

def batch_describe_images():
    print("=== 开始批量处理图片 ===")
    if not os.path.exists(IMAGE_FOLDER):
        print(f"文件夹不存在: {IMAGE_FOLDER}")
        return

    image_files = sorted([f for f in os.listdir(IMAGE_FOLDER) if f.lower().endswith(('.jpg', '.jpeg', '.png', '.gif'))])

    for filename in image_files:
        full_path = os.path.join(IMAGE_FOLDER, filename)
        print(f"\n处理图片: {filename}")
        describe_image(full_path)

    print("\n=== 图片处理完成！===")

if __name__ == "__main__":
    batch_describe_images()