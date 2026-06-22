#!/usr/bin/env python3
"""
修复 WeFlow 导出数据中语音文件关联错误的问题

问题：部分消息的 content 字段指向了错误的语音文件
解决：通过时间戳匹配找到正确的语音文件
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from datetime import datetime

from wechat_relationship_ai.services.object_paths import object_derived_path, object_path

def extract_timestamp_from_filename(filename: str) -> int | None:
    """从语音文件名提取时间戳（第4个数字）"""
    # voice_wxid_nu30glk31dhf22_1897_1738826207_xxx.wav
    #                              ^--- 这是时间戳
    parts = filename.split("_")
    if len(parts) >= 4:
        try:
            return int(parts[3])
        except (ValueError, IndexError):
            pass
    return None

def parse_time(formatted_time: str) -> int:
    """将格式化时间转为时间戳"""
    # 2025-02-07 17:01:51 -> timestamp
    dt = datetime.strptime(formatted_time, "%Y-%m-%d %H:%M:%S")
    return int(dt.timestamp())

def find_closest_voice_file(message_time: int, transcripts: list[dict]) -> str | None:
    """根据消息时间找到最接近的语音文件"""
    closest = None
    min_diff = float('inf')

    for transcript in transcripts:
        filename = transcript["filename"]
        file_timestamp = extract_timestamp_from_filename(filename)

        if file_timestamp is None:
            continue

        diff = abs(file_timestamp - message_time)

        # 如果时间差在 5 分钟内，且更接近
        if diff < 300 and diff < min_diff:
            min_diff = diff
            closest = filename

    return closest

def fix_voice_file_associations():
    """修复语音文件关联"""
    print("修复 WeFlow 语音文件关联错误")
    print("="*80)

    # 加载数据
    data_path = object_path("data_json", "data/data.json")
    transcripts_path = object_path("transcripts_jsonl", "data/voice_transcriptions.jsonl")

    with open(data_path, encoding="utf-8") as f:
        data = json.load(f)

    transcripts = []
    with open(transcripts_path, encoding="utf-8") as f:
        for line in f:
            transcripts.append(json.loads(line))

    print(f"加载了 {len(data['messages'])} 条消息")
    print(f"加载了 {len(transcripts)} 条语音转写")

    # 查找有问题的语音消息
    fixes = []
    voice_messages = [m for m in data["messages"] if m.get("type") == "语音消息"]

    for msg in voice_messages:
        local_id = msg.get("localId")
        content = msg.get("content", "")
        formatted_time = msg.get("formattedTime")

        if not content or not formatted_time:
            continue

        # 如果 content 是路径，提取文件名
        if "/" in content or "\\" in content:
            content_filename = Path(content).name
        else:
            content_filename = content

        # 检查文件名中的编号是否与 localId 匹配
        # voice_wxid_nu30glk31dhf22_2013_xxx.wav
        match = re.search(r'_(\d+)_\d+_\d+\.', content_filename)
        if match:
            file_number = int(match.group(1))

            # 如果文件编号与 localId 相差很大，可能有问题
            if abs(file_number - local_id) > 100:
                message_time = parse_time(formatted_time)
                correct_file = find_closest_voice_file(message_time, transcripts)

                if correct_file and correct_file != content_filename:
                    fixes.append({
                        "local_id": local_id,
                        "time": formatted_time,
                        "wrong_file": content_filename,
                        "correct_file": correct_file,
                        "time_diff": abs(extract_timestamp_from_filename(correct_file) - message_time)
                    })

    print(f"\n发现 {len(fixes)} 条可能有问题的语音消息")

    if fixes:
        print(f"\n前 10 条修复建议：")
        for i, fix in enumerate(fixes[:10], 1):
            print(f"\n{i}. localId={fix['local_id']} ({fix['time']})")
            print(f"   错误文件: {fix['wrong_file']}")
            print(f"   正确文件: {fix['correct_file']}")
            print(f"   时间差: {fix['time_diff']} 秒")

    # 保存修复建议
    output_path = object_derived_path("voice_file_fixes.json", "data/derived/voice_file_fixes.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(fixes, f, ensure_ascii=False, indent=2)

    print(f"\n修复建议已保存到: {output_path}")
    print(f"总计: {len(fixes)} 条需要修复")

    return fixes

if __name__ == "__main__":
    fixes = fix_voice_file_associations()
