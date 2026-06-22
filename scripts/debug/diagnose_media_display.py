#!/usr/bin/env python3
"""
诊断多媒体显示问题的脚本

检查：
1. 语音消息的 sender 映射是否正确
2. 语音转文字是否正确加载
3. Emoji 是否被正确识别为 emoji 而非 image
4. 媒体文件路径是否正确
"""
from __future__ import annotations

import json
from pathlib import Path
from collections import Counter

from wechat_relationship_ai.services.object_paths import object_path

# 读取数据文件
data_path = object_path("data_json", "data/data.json")
messages_path = object_path("messages", "data/derived/messages.jsonl")
transcripts_path = object_path("transcripts_jsonl", "data/voice_transcriptions.jsonl")

def load_sample_raw_messages(limit=100):
    """加载原始消息样本"""
    with open(data_path, encoding="utf-8") as f:
        data = json.load(f)
        return data["messages"][:limit]

def load_sample_clean_messages(limit=100):
    """加载清洗后的消息样本"""
    messages = []
    with open(messages_path, encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i >= limit:
                break
            messages.append(json.loads(line))
    return messages

def load_transcripts():
    """加载语音转写"""
    transcripts = {}
    with open(transcripts_path, encoding="utf-8") as f:
        for line in f:
            item = json.loads(line)
            # 从文件名提取 localId
            filename = item["filename"]
            # voice_wxid_nu30glk31dhf22_10001_1750508379_18877613841462448.wav
            # 提取倒数第三个下划线后的数字
            parts = filename.split("_")
            if len(parts) >= 3:
                try:
                    local_id = parts[-3]
                    transcripts[local_id] = item["text"]
                except (ValueError, IndexError):
                    pass
    return transcripts

def diagnose_messages():
    """诊断消息问题"""
    print("=" * 80)
    print("多媒体显示问题诊断报告")
    print("=" * 80)

    # 加载数据
    raw_messages = load_sample_raw_messages(100)
    clean_messages = load_sample_clean_messages(100)
    transcripts = load_transcripts()

    print(f"\n📊 数据统计:")
    print(f"  - 原始消息样本: {len(raw_messages)} 条")
    print(f"  - 清洗消息样本: {len(clean_messages)} 条")
    print(f"  - 语音转写总数: {len(transcripts)} 条")

    # 统计消息类型
    raw_types = Counter()
    clean_kinds = Counter()
    for msg in raw_messages:
        raw_types[msg.get("type")] += 1
    for msg in clean_messages:
        clean_kinds[msg.get("kind")] += 1

    print(f"\n📋 原始消息类型分布:")
    for msg_type, count in raw_types.most_common():
        print(f"  - {msg_type}: {count} 条")

    print(f"\n📋 清洗后消息类型分布:")
    for kind, count in clean_kinds.most_common():
        print(f"  - {kind}: {count} 条")

    # 问题1: 检查语音消息的 sender 映射
    print(f"\n🎤 语音消息 Sender 映射检查:")
    voice_messages = [msg for msg in clean_messages if msg.get("kind") == "voice"]
    if voice_messages:
        print(f"  找到 {len(voice_messages)} 条语音消息")
        for i, msg in enumerate(voice_messages[:5], 1):
            raw_msg = next((m for m in raw_messages if str(m.get("localId")) == msg.get("message_id")), None)
            if raw_msg:
                is_send = raw_msg.get("isSend")
                sender = msg.get("sender")
                print(f"  [{i}] localId={msg.get('message_id')}, isSend={is_send}, sender={sender}")
                if (is_send == 1 and sender != "USER_A") or (is_send == 0 and sender != "USER_B"):
                    print(f"      ⚠️  错误: isSend={is_send} 应该映射到 {'USER_A' if is_send == 1 else 'USER_B'}，实际是 {sender}")
    else:
        print("  ⚠️  未找到语音消息")

    # 问题2: 检查语音转文字是否正确加载
    print(f"\n📝 语音转文字加载检查:")
    voice_with_transcript = 0
    voice_without_transcript = 0
    for msg in clean_messages:
        if msg.get("kind") == "voice":
            msg_id = msg.get("message_id")
            has_transcript = msg.get("transcript_text") not in (None, "")
            transcript_in_file = msg_id in transcripts

            if has_transcript:
                voice_with_transcript += 1
            else:
                voice_without_transcript += 1
                if transcript_in_file:
                    print(f"  ⚠️  localId={msg_id}: 转写文件中有，但消息中缺失")
                    print(f"      转写内容: {transcripts[msg_id][:50]}...")

    print(f"  - 有转文字: {voice_with_transcript} 条")
    print(f"  - 无转文字: {voice_without_transcript} 条")

    # 问题3: 检查 Emoji 是否被误识别为 image
    print(f"\n😀 Emoji 识别检查:")
    emoji_messages = [msg for msg in clean_messages if msg.get("kind") == "emoji"]
    image_messages = [msg for msg in clean_messages if msg.get("kind") == "image"]

    print(f"  - Emoji 消息: {len(emoji_messages)} 条")
    print(f"  - Image 消息: {len(image_messages)} 条")

    # 检查原始数据中的表情消息
    raw_emoji = [msg for msg in raw_messages if msg.get("type") == "动画表情" or msg.get("localType") == 47]
    print(f"  - 原始数据中表情: {len(raw_emoji)} 条")

    if len(raw_emoji) != len(emoji_messages):
        print(f"  ⚠️  不匹配: 原始 {len(raw_emoji)} vs 清洗后 {len(emoji_messages)}")
        for raw_msg in raw_emoji[:3]:
            local_id = str(raw_msg.get("localId"))
            clean_msg = next((m for m in clean_messages if m.get("message_id") == local_id), None)
            if clean_msg:
                print(f"      localId={local_id}: 原始type={raw_msg.get('type')}, 清洗后kind={clean_msg.get('kind')}")

    # 问题4: 检查媒体文件路径
    print(f"\n📂 媒体文件路径检查:")

    # 检查 emoji 的 CDN URL
    for msg in emoji_messages[:3]:
        msg_id = msg.get("message_id")
        raw_msg = next((m for m in raw_messages if str(m.get("localId")) == msg_id), None)
        if raw_msg:
            emoji_url = raw_msg.get("emojiCdnUrl")
            emoji_md5 = raw_msg.get("emojiMd5")
            print(f"  Emoji localId={msg_id}:")
            print(f"    - CDN URL: {'有' if emoji_url else '无'}")
            print(f"    - MD5: {emoji_md5 if emoji_md5 else '无'}")

    # 检查 voice 的文件路径
    print(f"\n  语音文件路径:")
    for msg in voice_messages[:3]:
        msg_id = msg.get("message_id")
        raw_msg = next((m for m in raw_messages if str(m.get("localId")) == msg_id), None)
        if raw_msg:
            voice_filename = raw_msg.get("voiceFilename")
            print(f"  Voice localId={msg_id}:")
            print(f"    - voiceFilename: {voice_filename if voice_filename else '无'}")

    print("\n" + "=" * 80)
    print("诊断完成")
    print("=" * 80)

if __name__ == "__main__":
    diagnose_messages()
