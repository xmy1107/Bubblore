from __future__ import annotations

import re
from pathlib import Path, PureWindowsPath

from wechat_relationship_ai.domain.schemas import VoiceTranscript


VOICE_LOCAL_ID_PATTERN = re.compile(r"^voice_.+?_(?P<local_id>\d+)_\d+_\d+\.[^.]+$")


def voice_filename_basename(filename: str) -> str:
    return Path(PureWindowsPath(filename).name).name


def local_id_from_voice_filename(filename: str) -> int | None:
    match = VOICE_LOCAL_ID_PATTERN.match(voice_filename_basename(filename))
    if not match:
        return None
    return int(match.group("local_id"))


def load_voice_transcripts(
    path: Path,
    *,
    limit: int | None = None,
    missing_ok: bool = False,
) -> dict[int, VoiceTranscript]:
    """加载语音转写，返回按 local_id 索引的字典"""
    if not path.exists():
        if missing_ok:
            return {}
        raise FileNotFoundError(path)

    transcripts: dict[int, VoiceTranscript] = {}
    with path.open("r", encoding="utf-8") as file:
        for index, line in enumerate(file):
            if limit is not None and index >= limit:
                break
            line = line.strip()
            if not line:
                continue
            transcript = VoiceTranscript.model_validate_json(line)
            local_id = local_id_from_voice_filename(transcript.filename)
            if local_id is not None:
                transcripts[local_id] = transcript
    return transcripts


def load_voice_transcripts_by_filename(
    path: Path,
    *,
    limit: int | None = None,
    missing_ok: bool = False,
) -> dict[str, VoiceTranscript]:
    """加载语音转写，返回按文件名 basename 索引的字典"""
    if not path.exists():
        if missing_ok:
            return {}
        raise FileNotFoundError(path)

    transcripts: dict[str, VoiceTranscript] = {}
    with path.open("r", encoding="utf-8") as file:
        for index, line in enumerate(file):
            if limit is not None and index >= limit:
                break
            line = line.strip()
            if not line:
                continue
            transcript = VoiceTranscript.model_validate_json(line)
            basename = voice_filename_basename(transcript.filename)
            transcripts[basename] = transcript
    return transcripts
