from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PureWindowsPath
from typing import Any
from urllib.parse import quote


IMAGE_MEDIA_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".heic"}
VOICE_MEDIA_EXTENSIONS = {".amr", ".silk", ".mp3", ".wav", ".m4a", ".ogg", ".aac"}
VIDEO_MEDIA_EXTENSIONS = {".mp4", ".mov", ".m4v", ".webm"}
FILE_MEDIA_EXTENSIONS = {
    ".doc",
    ".docx",
    ".key",
    ".numbers",
    ".pages",
    ".pdf",
    ".ppt",
    ".pptx",
    ".txt",
    ".xls",
    ".xlsx",
    ".zip",
}
MEDIA_KIND_ALIASES = {
    "image": {"image", "images"},
    "emoji": {"emoji", "emojis"},
    "voice": {"voice", "voices"},
    "video": {"video", "videos"},
    "file": {"file", "files"},
}
ALL_MEDIA_ALIASES = set().union(*MEDIA_KIND_ALIASES.values())
MEDIA_KINDS = {"image", "emoji", "voice", "video", "file"}
MEDIA_DIR_ENV_VARS = {
    "image": "WECHAT_AI_IMAGE_DIR",
    "emoji": "WECHAT_AI_EMOJI_DIR",
    "voice": "WECHAT_AI_VOICE_DIR",
    "video": "WECHAT_AI_VIDEO_DIR",
    "file": "WECHAT_AI_FILE_DIR",
}
OBJECT_MEDIA_DIRS = {
    "image": ("images", "image"),
    "emoji": ("emojis", "emoji"),
    "voice": ("voices", "voice"),
    "video": ("videos", "video"),
    "file": ("file", "files"),
}
VOICE_TIMESTAMP_PATTERN = re.compile(r"_(\d{10,})_\d+\.[^.]+$")
WECHAT_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


@dataclass(frozen=True)
class MediaCandidate:
    path: Path
    source: str
    confidence: float
    reason: str


def media_basename(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    return Path(PureWindowsPath(text).name).name


def media_path_parts(value: Any) -> list[str]:
    text = str(value or "").strip().replace("\\", "/")
    if not text:
        return []
    return [part for part in text.split("/") if part and part != "."]


def relative_media_path_for_kind(value: Any, kind: str) -> Path | None:
    parts = media_path_parts(value)
    if not parts:
        return None
    aliases = MEDIA_KIND_ALIASES.get(kind, set())
    for index, part in enumerate(parts):
        lowered = part.lower()
        if lowered in aliases:
            tail = [item for item in parts[index + 1 :] if item != ".."]
            if tail:
                return Path(*tail)
            return None
        if lowered in ALL_MEDIA_ALIASES:
            return None
    if len(parts) == 1 and parts[0] != "..":
        return Path(parts[0])
    return None


def media_path_from_raw_content(content: str) -> str | None:
    cleaned = str(content or "").strip()
    if not cleaned:
        return None
    if not (cleaned.startswith("<?xml") or cleaned.startswith("<msg")):
        if "/" in cleaned or "\\" in cleaned:
            return cleaned
        return None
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


def extract_voice_timestamp(filename: str) -> int | None:
    match = VOICE_TIMESTAMP_PATTERN.search(media_basename(filename))
    if not match:
        return None
    try:
        return int(match.group(1))
    except ValueError:
        return None


def parse_message_time(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, int | float):
        try:
            return datetime.fromtimestamp(value)
        except (OSError, OverflowError, ValueError):
            return None
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.isdigit():
        try:
            return datetime.fromtimestamp(int(text))
        except (OSError, OverflowError, ValueError):
            return None
    for parser in (
        lambda item: datetime.strptime(item, WECHAT_TIME_FORMAT),
        lambda item: datetime.fromisoformat(item.replace("Z", "+00:00")),
    ):
        try:
            return parser(text)
        except ValueError:
            continue
    return None


def first_non_empty_mapping_value(mapping: Mapping[str, Any], keys: list[str]) -> str | None:
    for key in keys:
        value = mapping.get(key)
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return None


def raw_duration_ms(raw_message: Mapping[str, Any]) -> int | None:
    for key in ["duration_ms", "durationMs", "voiceLength", "playLength", "length"]:
        value = raw_message.get(key)
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            continue
        if parsed > 0:
            return parsed
    return None


def infer_raw_media_kind(raw_message: Mapping[str, Any]) -> str:
    local_type = raw_message.get("localType")
    message_type = str(raw_message.get("type") or "")
    if local_type == 34 or "语音" in message_type:
        return "voice"
    if local_type == 3 or "图片" in message_type:
        return "image"
    if local_type == 47 or "表情" in message_type:
        return "emoji"
    if local_type == 43 or "视频" in message_type:
        return "video"
    if local_type == 49 or "文件" in message_type:
        return "file"
    return ""


def extract_raw_media_metadata(raw_message: Mapping[str, Any]) -> dict[str, Any]:
    kind = infer_raw_media_kind(raw_message)
    metadata: dict[str, Any] = {}
    if kind == "voice":
        voice_filename = first_non_empty_mapping_value(raw_message, ["voiceFilename", "voice_filename"])
        content_path = media_path_from_raw_content(str(raw_message.get("content") or ""))
        media_path = voice_filename or content_path
        if media_path:
            metadata["media_path"] = media_path
            metadata["media_name"] = media_basename(media_path)
    elif kind == "emoji":
        emoji_md5 = first_non_empty_mapping_value(raw_message, ["emojiMd5", "md5"])
        emoji_url = first_non_empty_mapping_value(raw_message, ["emojiCdnUrl", "cdnurl", "url"])
        if emoji_url and emoji_url.startswith(("http://", "https://")):
            metadata["media_url"] = emoji_url
        if emoji_md5:
            metadata["media_path"] = emoji_md5
            metadata["media_name"] = emoji_md5
    else:
        explicit = first_non_empty_mapping_value(
            raw_message,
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
                "filename",
                "fileName",
            ],
        )
        if explicit:
            metadata["media_path"] = explicit
            metadata["media_name"] = media_basename(explicit)
        elif kind in {"image", "video", "file"}:
            content_path = media_path_from_raw_content(str(raw_message.get("content") or ""))
            if content_path:
                metadata["media_path"] = content_path
                metadata["media_name"] = media_basename(content_path)
    duration_ms = raw_duration_ms(raw_message)
    if duration_ms:
        metadata["duration_ms"] = duration_ms
    if kind:
        metadata["kind"] = kind
    return metadata


class MediaService:
    def __init__(
        self,
        *,
        project_root: Path,
        raw_media_loader: Callable[[], dict[str, dict[str, Any]]] | None = None,
        voice_transcript_loader: Callable[[], dict[str, dict[str, str]]] | None = None,
        session_loader: Callable[[], dict[int, dict[str, Any]]] | None = None,
    ) -> None:
        self.project_root = project_root
        self._raw_media_loader = raw_media_loader or (lambda: {})
        self._voice_transcript_loader = voice_transcript_loader or (lambda: {})
        self._session_loader = session_loader or (lambda: {})
        self._voice_files: list[Path] | None = None

    def media_roots_for_kind(self, kind: str) -> list[Path]:
        roots: list[Path] = []
        env_name = MEDIA_DIR_ENV_VARS.get(kind)
        env_value = os.environ.get(env_name or "")
        if env_value:
            roots.append(Path(env_value))
        roots.extend(self.object_media_roots_for_kind(kind))
        if kind == "image":
            roots.extend(
                [
                    Path("data/images"),
                    self.project_root / "data/images",
                    Path("data/image"),
                    self.project_root / "data/image",
                ]
            )
        elif kind == "emoji":
            roots.extend(
                [
                    Path("data/emojis"),
                    self.project_root / "data/emojis",
                    Path("data/emoji"),
                    self.project_root / "data/emoji",
                ]
            )
        elif kind == "voice":
            roots.extend(
                [
                    Path("data/voice"),
                    self.project_root / "data/voice",
                    Path("data/voices"),
                    self.project_root / "data/voices",
                ]
            )
        elif kind == "video":
            roots.extend(
                [
                    Path("data/videos"),
                    self.project_root / "data/videos",
                    Path("data/video"),
                    self.project_root / "data/video",
                ]
            )
        elif kind == "file":
            roots.extend(
                [
                    Path("data/files"),
                    self.project_root / "data/files",
                    Path("data/file"),
                    self.project_root / "data/file",
                ]
            )
        deduped: list[Path] = []
        seen: set[str] = set()
        for root in roots:
            key = str(root)
            if key in seen:
                continue
            seen.add(key)
            deduped.append(root)
        return deduped

    def object_media_roots_for_kind(self, kind: str) -> list[Path]:
        try:
            from wechat_relationship_ai.infrastructure.env import load_env_file
            from wechat_relationship_ai.services.object_workspace_service import current_object_paths

            load_env_file()
            paths = current_object_paths()
        except Exception:
            return []
        if paths is None:
            return []

        roots: list[Path] = []
        for dirname in OBJECT_MEDIA_DIRS.get(kind, ()):
            root = paths.source_dir / dirname
            roots.append(root)
            if not root.is_absolute():
                roots.append(self.project_root / root)
        return roots

    def media_extensions_for_kind(self, kind: str) -> set[str]:
        if kind in {"image", "emoji"}:
            return IMAGE_MEDIA_EXTENSIONS
        if kind == "voice":
            return VOICE_MEDIA_EXTENSIONS
        if kind == "video":
            return VIDEO_MEDIA_EXTENSIONS
        if kind == "file":
            return FILE_MEDIA_EXTENSIONS
        return IMAGE_MEDIA_EXTENSIONS | VOICE_MEDIA_EXTENSIONS | VIDEO_MEDIA_EXTENSIONS | FILE_MEDIA_EXTENSIONS

    def find_in_kind_roots(self, kind: str, relative_path: Path, extensions: set[str]) -> Path | None:
        for root in self.media_roots_for_kind(kind):
            root_candidate = root / relative_path
            if root_candidate.exists() and root_candidate.suffix.lower() in extensions:
                return root_candidate
            if root_candidate.suffix:
                continue
            for extension in extensions:
                extension_candidate = root / f"{relative_path}{extension}"
                if extension_candidate.exists():
                    return extension_candidate
        return None

    def enrich_message_with_raw_media(self, message: Mapping[str, Any]) -> dict[str, Any]:
        message_id = str(message.get("message_id") or "").strip()
        enriched = dict(message)
        metadata = self._raw_media_loader().get(message_id) if message_id else None
        if metadata:
            for key, value in metadata.items():
                if key == "kind":
                    continue
                if enriched.get(key) in (None, "") and value not in (None, ""):
                    enriched[key] = value
        kind = str(enriched.get("kind") or (metadata.get("kind") if metadata else "") or "")
        transcript_metadata = self._voice_transcript_loader().get(message_id) if message_id and kind == "voice" else None
        if transcript_metadata:
            for key, value in transcript_metadata.items():
                if key == "transcript_text":
                    continue
                if enriched.get(key) in (None, "") and value not in (None, ""):
                    enriched[key] = value
        return enriched

    def media_candidates_for_message(self, message: Mapping[str, Any], *, prefer_thumb: bool = False) -> list[MediaCandidate]:
        message = self.enrich_message_with_raw_media(message)
        kind = str(message.get("kind") or "")
        extensions = self.media_extensions_for_kind(kind)
        candidates: list[MediaCandidate] = []
        if prefer_thumb:
            candidates.extend(
                self._path_candidates_from_raw(
                    message.get("thumb_path"),
                    kind,
                    extensions,
                    source="thumb_path",
                    confidence=0.95,
                )
            )
        if kind == "voice":
            candidates.extend(self._voice_time_candidates(message, extensions))
        candidates.extend(
            self._path_candidates_from_raw(
                message.get("media_path"),
                kind,
                extensions,
                source="media_path",
                confidence=0.7 if kind == "voice" else 0.9,
            )
        )
        candidates.extend(
            self._path_candidates_from_raw(
                message.get("media_name"),
                kind,
                extensions,
                source="media_name",
                confidence=0.65 if kind == "voice" else 0.85,
            )
        )
        deduped: list[MediaCandidate] = []
        seen: set[Path] = set()
        for candidate in sorted(candidates, key=lambda item: item.confidence, reverse=True):
            key = candidate.path.resolve()
            if key in seen:
                continue
            seen.add(key)
            deduped.append(candidate)
        return deduped

    def media_file_candidate(self, message: Mapping[str, Any], *, prefer_thumb: bool = False) -> Path | None:
        candidate = self.resolve_media_candidate(message, prefer_thumb=prefer_thumb)
        return candidate.path if candidate else None

    def resolve_media_candidate(self, message: Mapping[str, Any], *, prefer_thumb: bool = False) -> MediaCandidate | None:
        candidates = self.media_candidates_for_message(message, prefer_thumb=prefer_thumb)
        return candidates[0] if candidates else None

    def media_url_for_message(self, message: Mapping[str, Any], *, prefer_thumb: bool = False) -> str | None:
        message = self.enrich_message_with_raw_media(message)
        explicit_url = message.get("media_url")
        if isinstance(explicit_url, str) and explicit_url.startswith(("http://", "https://")):
            return explicit_url
        if prefer_thumb:
            thumb_url = message.get("thumb_url")
            if isinstance(thumb_url, str) and thumb_url.startswith(("http://", "https://")):
                return thumb_url
        path = self.media_file_candidate(message, prefer_thumb=prefer_thumb)
        if not path:
            return None
        suffix = quote(path.suffix.lstrip(".") or "bin")
        message_key = quote(str(message.get("message_id") or ""))
        thumb_marker = ".thumb" if prefer_thumb else ""
        return f"/api/media/messages/{message_key}{thumb_marker}.{suffix}"

    def prepare_message_for_display(self, message: Mapping[str, Any]) -> dict[str, Any]:
        message = self.enrich_message_with_raw_media(message)
        output = dict(message)
        kind = str(output.get("kind") or "")
        output.pop("media_path", None)
        output.pop("thumb_path", None)
        if output.get("media_name"):
            output["media_name"] = media_basename(output.get("media_name"))
        if kind in MEDIA_KINDS:
            media_url = self.media_url_for_message(message)
            if media_url:
                output["media_url"] = media_url
            if kind in {"image", "emoji"}:
                thumb_url = self.media_url_for_message(message, prefer_thumb=True)
                if thumb_url:
                    output["thumb_url"] = thumb_url
        return output

    def find_message_by_id(self, message_id: str) -> dict[str, Any] | None:
        for session in self._session_loader().values():
            for message in session.get("messages", []):
                if isinstance(message, dict) and str(message.get("message_id") or "") == message_id:
                    return dict(message)
        return None

    def is_allowed_media_path(self, path: Path, kind: str) -> bool:
        resolved = path.resolve()
        for root in self.media_roots_for_kind(kind):
            try:
                resolved.relative_to(root.resolve())
            except ValueError:
                continue
            return True
        return False

    def _path_candidates_from_raw(
        self,
        raw_path: Any,
        kind: str,
        extensions: set[str],
        *,
        source: str,
        confidence: float,
    ) -> list[MediaCandidate]:
        if not raw_path:
            return []
        raw_text = str(raw_path).strip()
        if raw_text.startswith(("http://", "https://")):
            return []
        candidates: list[MediaCandidate] = []
        candidate = Path(raw_text)
        if candidate.is_absolute() and candidate.exists() and candidate.suffix.lower() in extensions:
            candidates.append(MediaCandidate(candidate, source, confidence, "absolute path"))
        if not candidate.is_absolute() and candidate.exists() and candidate.suffix.lower() in extensions:
            candidates.append(MediaCandidate(candidate, source, confidence, "cwd-relative path"))
        project_candidate = self.project_root / candidate
        if not candidate.is_absolute() and project_candidate.exists() and project_candidate.suffix.lower() in extensions:
            candidates.append(MediaCandidate(project_candidate, source, confidence, "project-relative path"))
        relative_path = relative_media_path_for_kind(raw_text, kind)
        if relative_path:
            root_candidate = self.find_in_kind_roots(kind, relative_path, extensions)
            if root_candidate:
                candidates.append(MediaCandidate(root_candidate, source, confidence, "kind-root path"))
        return candidates

    def _voice_time_candidates(self, message: Mapping[str, Any], extensions: set[str]) -> list[MediaCandidate]:
        message_time = parse_message_time(message.get("time") or message.get("formattedTime") or message.get("createTime"))
        if not message_time:
            return []
        message_timestamp = int(message_time.timestamp())
        matches: list[MediaCandidate] = []
        for path in self._indexed_voice_files(extensions):
            timestamp = extract_voice_timestamp(path.name)
            if timestamp is None:
                continue
            diff = abs(timestamp - message_timestamp)
            if diff > 300:
                continue
            confidence = 0.8 + max(0.0, 1.0 - diff / 300) * 0.2
            matches.append(
                MediaCandidate(
                    path,
                    "voice_time",
                    confidence,
                    f"voice timestamp differs from message time by {diff}s",
                )
            )
        return sorted(matches, key=lambda item: item.confidence, reverse=True)

    def _indexed_voice_files(self, extensions: set[str]) -> list[Path]:
        if self._voice_files is not None:
            return self._voice_files
        files: list[Path] = []
        seen_roots: set[Path] = set()
        for root in self.media_roots_for_kind("voice"):
            resolved_root = root.resolve()
            if resolved_root in seen_roots:
                continue
            seen_roots.add(resolved_root)
            if not root.exists():
                continue
            files.extend(path for path in root.rglob("*") if path.is_file() and path.suffix.lower() in extensions)
        self._voice_files = files
        return files
