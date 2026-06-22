from __future__ import annotations

import argparse
import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from pydantic import TypeAdapter

from wechat_relationship_ai.domain.schemas import CleanMessage, MessageKind, Sender, Session
from wechat_relationship_ai.services.object_paths import object_path
from .weflow_reader import iter_weflow_messages
from .voice_transcripts import load_voice_transcripts, load_voice_transcripts_by_filename, voice_filename_basename


SESSION_GAP_SECONDS = 5 * 60 * 60
SESSION_LIST_ADAPTER = TypeAdapter(list[Session])


def parse_time(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def normalize_sender(message: dict[str, Any]) -> Sender:
    is_send = message.get("isSend")
    if is_send == 1:
        return Sender.USER_A
    if is_send == 0:
        return Sender.USER_B
    return Sender.UNKNOWN


def normalize_kind(message: dict[str, Any]) -> MessageKind:
    local_type = message.get("localType")
    message_type = str(message.get("type") or "")
    content = str(message.get("content") or "")

    if local_type == 1 or message_type == "文本消息":
        return MessageKind.TEXT
    if local_type == 34 or "语音" in message_type or content.startswith("[语音"):
        return MessageKind.VOICE
    if local_type == 3 or "图片" in message_type:
        return MessageKind.IMAGE
    if local_type == 47 or "表情" in message_type:
        return MessageKind.EMOJI
    if local_type == 43 or "视频" in message_type:
        return MessageKind.VIDEO
    if local_type == 49 or "文件" in message_type:
        return MessageKind.FILE
    if local_type == 10000 or "系统" in message_type:
        return MessageKind.SYSTEM
    xml_kind = infer_xml_message_kind(content)
    if xml_kind is not None:
        return xml_kind
    return MessageKind.OTHER


def normalize_text(message: dict[str, Any], kind: MessageKind, transcript_text: str | None = None) -> str:
    if kind == MessageKind.VOICE and transcript_text:
        return transcript_text
    text = str(message.get("voiceTranscription") or message.get("content") or "").strip()
    if kind == MessageKind.VOICE:
        return text if text and not text.startswith("[语音") else "[语音]"
    media_placeholders = {
        MessageKind.IMAGE: "[图片]",
        MessageKind.EMOJI: "[表情包]",
        MessageKind.VIDEO: "[视频]",
        MessageKind.FILE: "[文件]",
    }
    if kind in media_placeholders:
        return media_placeholders[kind]
    if kind == MessageKind.OTHER and not text:
        return "[其他消息]"
    if kind == MessageKind.OTHER and looks_like_xml_message(text):
        return "[其他消息]"
    return text


def first_non_empty(message: dict[str, Any], keys: Iterable[str]) -> str | None:
    for key in keys:
        value = message.get(key)
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return None


def media_path_from_content(content: str) -> str | None:
    cleaned = content.strip()
    if not cleaned:
        return None
    if looks_like_xml_message(cleaned):
        try:
            root = ET.fromstring(cleaned)
        except ET.ParseError:
            return None
        candidates: list[str] = []
        for element in root.iter():
            for attr in ["cdnmidimgurl", "cdnthumburl", "cdnattachurl", "cdnurl", "url", "path", "md5", "fileid"]:
                value = element.attrib.get(attr)
                if value:
                    candidates.append(value)
        for element_path in ["./appmsg/url", "./appmsg/appattach/cdnattachurl"]:
            value = root.findtext(element_path)
            if value:
                candidates.append(value)
        return next(
            (
                item.strip()
                for item in candidates
                if item and (item.startswith(("http://", "https://")) or "/" in item or "\\" in item)
            ),
            None,
        )
    if os.path.sep in cleaned or "/" in cleaned or "\\" in cleaned:
        return cleaned
    return None


def normalize_media_path(message: dict[str, Any], kind: MessageKind, transcript_filename: str | None = None) -> str | None:
    if kind not in {MessageKind.VOICE, MessageKind.IMAGE, MessageKind.EMOJI, MessageKind.VIDEO, MessageKind.FILE}:
        return None
    if kind == MessageKind.VOICE and transcript_filename:
        return voice_filename_basename(transcript_filename)
    explicit = first_non_empty(
        message,
        [
            "mediaPath",
            "media_path",
            "filePath",
            "file_path",
            "localPath",
            "local_path",
            "path",
            "src",
            "url",
            "originImagePath",
            "bigImagePath",
            "thumbPath",
            "thumb_path",
            "imagePath",
            "audioPath",
            "voicePath",
            "voiceFilename",
        ],
    )
    emoji_md5 = first_non_empty(message, ["emojiMd5", "md5"])
    if kind == MessageKind.EMOJI and emoji_md5:
        return emoji_md5
    if explicit:
        return explicit
    return media_path_from_content(str(message.get("content") or ""))


def normalize_thumb_path(message: dict[str, Any]) -> str | None:
    return first_non_empty(message, ["thumbPath", "thumb_path", "thumb", "thumbnail", "thumbnailPath"])


def normalize_media_url(message: dict[str, Any], media_path: str | None, kind: MessageKind) -> str | None:
    if kind == MessageKind.EMOJI:
        url = first_non_empty(message, ["emojiCdnUrl", "cdnurl", "url"])
        if url and re.match(r"^https?://", url):
            return url
    if media_path and re.match(r"^https?://", media_path):
        return media_path
    return None


def normalize_duration_ms(message: dict[str, Any]) -> int | None:
    for key in ["duration_ms", "durationMs", "voiceLength", "playLength", "length"]:
        value = message.get(key)
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            continue
        if parsed > 0:
            return parsed
    return None


def looks_like_xml_message(text: str) -> bool:
    return text.lstrip().startswith("<?xml") or text.lstrip().startswith("<msg")


def infer_xml_message_kind(text: str) -> MessageKind | None:
    if not looks_like_xml_message(text):
        return None
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return MessageKind.OTHER

    app_type = root.findtext("./appmsg/type")
    file_ext = root.findtext("./appmsg/appattach/fileext")

    if app_type == "8":
        return MessageKind.EMOJI
    if file_ext in {"pic", "jpg", "jpeg", "png", "gif", "webp"}:
        return MessageKind.IMAGE
    if file_ext in {"mp4", "mov", "avi"}:
        return MessageKind.VIDEO
    if file_ext:
        return MessageKind.FILE
    return MessageKind.OTHER


def extract_timestamp_from_voice_filename(filename: str) -> int | None:
    """从语音文件名提取时间戳（第4个下划线后的数字）"""
    import re
    # voice_wxid_nu30glk31dhf22_1897_1738826207_xxx.wav
    #                                  ^--- 时间戳
    match = re.search(r'_(\d{10,})_\d+\.', filename)
    if match:
        try:
            return int(match.group(1))
        except (ValueError, TypeError):
            pass
    return None


def find_voice_transcript_by_time(
    message_time: datetime,
    voice_transcripts_by_filename: dict[str, Any],
    max_diff_seconds: int = 300
) -> Any | None:
    """
    通过消息时间找到最接近的语音转写

    当 WeFlow 导出的文件名不可靠时，使用时间戳作为备选匹配方式
    """
    message_timestamp = int(message_time.timestamp())
    closest_transcript = None
    min_diff = float('inf')

    for filename, transcript in voice_transcripts_by_filename.items():
        file_timestamp = extract_timestamp_from_voice_filename(filename)
        if file_timestamp is None:
            continue

        diff = abs(file_timestamp - message_timestamp)

        # 如果时间差在允许范围内，且更接近
        if diff < max_diff_seconds and diff < min_diff:
            min_diff = diff
            closest_transcript = transcript

    return closest_transcript


def extract_file_number_from_voice_filename(filename: str) -> int | None:
    """从语音文件名提取文件编号（第3个下划线后的数字）"""
    import re
    match = re.search(r'_(\d+)_\d+_\d+\.', filename)
    if match:
        try:
            return int(match.group(1))
        except (ValueError, TypeError):
            pass
    return None


def is_voice_filename_suspicious(filename: str, local_id: int, threshold: int = 1000) -> bool:
    """
    检查语音文件名是否可疑（文件编号与 localId 差异过大）

    WeFlow 导出数据存在 bug：部分消息的 content 指向了错误的语音文件。
    通过检查文件编号与 localId 的差异来判断文件名是否可疑。
    """
    file_number = extract_file_number_from_voice_filename(filename)
    if file_number is None:
        return False

    diff = abs(file_number - local_id)
    return diff > threshold


def iter_clean_messages(
    raw_messages: Iterable[dict[str, Any]],
    voice_transcripts: dict[int, Any] | None = None,
    voice_transcripts_by_filename: dict[str, Any] | None = None,
) -> Iterable[CleanMessage]:
    """
    处理原始消息，生成清洗后的消息

    Args:
        raw_messages: 原始消息列表
        voice_transcripts: 按 local_id 索引的语音转写（已废弃，保留兼容）
        voice_transcripts_by_filename: 按文件名 basename 索引的语音转写
    """
    voice_transcripts = voice_transcripts or {}
    voice_transcripts_by_filename = voice_transcripts_by_filename or {}

    for message in raw_messages:
        formatted_time = message.get("formattedTime")
        local_id = message.get("localId")
        if not formatted_time or local_id is None:
            continue

        kind = normalize_kind(message)

        # 对于语音消息，尝试通过文件名匹配转写
        transcript = None
        transcript_text = None
        transcript_filename = None

        if kind == MessageKind.VOICE:
            # 获取消息时间（用于时间戳验证）
            message_time = parse_time(str(formatted_time))
            message_timestamp = int(message_time.timestamp())

            # 收集所有可能的文件名候选
            voice_path_candidates = []

            # 候选1: voiceFilename 字段（需要验证时间戳）
            voice_filename_field = first_non_empty(
                message,
                ["voiceFilename", "voice_filename", "voicePath", "voice_path"]
            )
            if voice_filename_field:
                # 检查时间戳是否合理（差异不超过10分钟）
                file_timestamp = extract_timestamp_from_voice_filename(voice_filename_field)
                time_diff = abs(file_timestamp - message_timestamp) if file_timestamp else float('inf')
                is_time_valid = time_diff < 600  # 10分钟

                voice_path_candidates.append(("voiceFilename", voice_filename_field, is_time_valid))

            # 候选2: content 字段（需要验证编号和时间戳）
            content_path = media_path_from_content(str(message.get("content") or ""))
            if content_path:
                content_basename = voice_filename_basename(str(content_path))

                # 检查文件编号是否可疑
                is_number_suspicious = is_voice_filename_suspicious(content_basename, int(local_id))

                # 检查时间戳是否合理
                file_timestamp = extract_timestamp_from_voice_filename(content_basename)
                time_diff = abs(file_timestamp - message_timestamp) if file_timestamp else float('inf')
                is_time_valid = time_diff < 600  # 10分钟

                # 只有时间戳合理且编号不可疑，才认为可靠
                is_reliable = is_time_valid and not is_number_suspicious

                voice_path_candidates.append(("content", content_path, is_reliable))

            # 按可靠性排序（可靠的在前）
            voice_path_candidates.sort(key=lambda x: x[2], reverse=True)

            # 尝试每个候选，找到第一个有转写的
            for source, voice_path, is_reliable in voice_path_candidates:
                voice_basename = voice_filename_basename(str(voice_path))
                candidate_transcript = voice_transcripts_by_filename.get(voice_basename)

                if candidate_transcript and candidate_transcript.text and candidate_transcript.text.strip():
                    # 如果是不可靠的候选，记录一下（但仍然使用）
                    transcript = candidate_transcript
                    break

            # 如果所有候选都没找到转写，或者所有候选都不可靠，使用时间戳匹配
            if not transcript or (voice_path_candidates and not any(x[2] for x in voice_path_candidates)):
                transcript = find_voice_transcript_by_time(message_time, voice_transcripts_by_filename)

            # 如果时间戳匹配也失败，回退到 local_id 匹配（已废弃，但保留兼容）
            if not transcript:
                try:
                    local_id_int = int(local_id)
                    transcript = voice_transcripts.get(local_id_int)
                except (TypeError, ValueError):
                    pass

            if transcript:
                transcript_text = str(transcript.text).strip() if transcript.text else None
                transcript_filename = str(transcript.filename).strip() if transcript.filename else None

        text = normalize_text(message, kind, transcript_text)
        if not text:
            continue
        media_path = normalize_media_path(message, kind, transcript_filename)
        media_url = normalize_media_url(message, media_path, kind)

        yield CleanMessage(
            message_id=str(local_id),
            time=parse_time(str(formatted_time)),
            sender=normalize_sender(message),
            kind=kind,
            text=text,
            transcript_text=transcript_text if kind == MessageKind.VOICE else None,
            source_type=message.get("type"),
            media_path=media_path,
            thumb_path=normalize_thumb_path(message),
            media_url=media_url,
            media_name=Path(media_path).name if media_path else None,
            duration_ms=normalize_duration_ms(message),
            evidence_ref=f"localId:{local_id}",
        )


def build_sessions(messages: list[CleanMessage], gap_seconds: int = SESSION_GAP_SECONDS) -> list[Session]:
    if not messages:
        return []

    sessions: list[Session] = []
    current: list[CleanMessage] = []

    for message in sorted(messages, key=lambda item: item.time):
        if current:
            gap = (message.time - current[-1].time).total_seconds()
            if gap > gap_seconds:
                sessions.append(make_session(len(sessions) + 1, current))
                current = []
        current.append(message)

    if current:
        sessions.append(make_session(len(sessions) + 1, current))

    return sessions


def make_session(session_id: int, messages: list[CleanMessage]) -> Session:
    return Session(
        session_id=session_id,
        start_time=messages[0].time,
        end_time=messages[-1].time,
        message_count=len(messages),
        messages=messages,
    )


def load_clean_messages(
    data_path: Path,
    transcripts_path: Path | None = None,
    sample_messages: int | None = None,
    sample_transcripts: int | None = None,
    max_data_lines: int | None = None,
) -> list[CleanMessage]:
    raw_messages = iter_weflow_messages(
        data_path,
        limit=sample_messages,
        max_lines=max_data_lines,
    )

    # 加载语音转写：优先使用按文件名索引的方式
    voice_transcripts_by_filename = {}
    voice_transcripts = {}

    if transcripts_path is not None:
        # 按文件名索引（主要方式）
        voice_transcripts_by_filename = load_voice_transcripts_by_filename(
            transcripts_path,
            limit=sample_transcripts,
            missing_ok=True
        )
        # 按 local_id 索引（兼容旧方式）
        voice_transcripts = load_voice_transcripts(
            transcripts_path,
            limit=sample_transcripts,
            missing_ok=True
        )

    return list(iter_clean_messages(
        raw_messages,
        voice_transcripts=voice_transcripts,
        voice_transcripts_by_filename=voice_transcripts_by_filename
    ))


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean WeFlow messages and split them into sessions.")
    parser.add_argument("--data", type=Path, default=object_path("data_json", "data/data.json"))
    parser.add_argument("--transcripts", type=Path, default=object_path("transcripts_jsonl", "data/voice_transcriptions.jsonl"))
    parser.add_argument("--messages-output", type=Path, default=object_path("messages", "data/derived/messages.jsonl"))
    parser.add_argument("--sessions-output", type=Path, default=object_path("sessions", "data/derived/sessions.json"))
    parser.add_argument("--sample-messages", type=int, default=None)
    parser.add_argument("--sample-transcripts", type=int, default=None)
    parser.add_argument("--max-data-lines", type=int, default=None)
    parser.add_argument("--gap-hours", type=float, default=5)
    args = parser.parse_args()

    messages = load_clean_messages(
        args.data,
        transcripts_path=args.transcripts,
        sample_messages=args.sample_messages,
        sample_transcripts=args.sample_transcripts,
        max_data_lines=args.max_data_lines,
    )
    sessions = build_sessions(messages, gap_seconds=int(args.gap_hours * 60 * 60))

    args.messages_output.parent.mkdir(parents=True, exist_ok=True)
    with args.messages_output.open("w", encoding="utf-8") as file:
        for message in messages:
            file.write(message.model_dump_json() + "\n")

    args.sessions_output.parent.mkdir(parents=True, exist_ok=True)
    with args.sessions_output.open("w", encoding="utf-8") as file:
        file.write(SESSION_LIST_ADAPTER.dump_json(sessions, indent=2).decode("utf-8"))

    print(
        json.dumps(
            {
                "messages": len(messages),
                "sessions": len(sessions),
                "messages_output": str(args.messages_output),
                "sessions_output": str(args.sessions_output),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
