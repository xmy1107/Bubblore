from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from pydantic import TypeAdapter

from wechat_relationship_ai.domain.schemas import CleanMessage, RedactionStats, Session
from wechat_relationship_ai.services.object_paths import object_path


MESSAGE_LIST_ADAPTER = TypeAdapter(list[CleanMessage])
SESSION_LIST_ADAPTER = TypeAdapter(list[Session])
ID_CARD_CANDIDATE_PATTERN = re.compile(r"(?<!\d)(?P<value>\d{17}[\dXx])(?!\d)")
ID_CARD_CHECK_WEIGHTS = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
ID_CARD_CHECK_CODES = "10X98765432"


PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("PHONE", re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")),
    ("EMAIL", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("URL", re.compile(r"https?://[^\s]+")),
    ("WECHAT_ID", re.compile(r"(?i)(?<![A-Za-z0-9_])wxid_[a-z0-9_]{6,}(?![A-Za-z0-9_])")),
]

CONTEXTUAL_NUMBER_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "PHONE_TAIL",
        re.compile(r"(?P<prefix>(?:手机|手机号|电话|号码|尾号|后四位|后4位|末四位|末4位|四位)[^\d]{0,8})(?P<value>\d{3,6})(?!\d)"),
    ),
    (
        "ID_TAIL",
        re.compile(r"(?P<prefix>(?:身份证|证件号|证件|身份证号)[^\d]{0,8})(?P<value>\d{3,8}[\dXx]?)(?!\d)"),
    ),
    (
        "ID_CARD",
        re.compile(r"(?P<prefix>(?:身份证|证件号|身份证号)[^\d]{0,8})(?P<value>\d{17}[\dXx])(?!\d)"),
    ),
]


class Redactor:
    def __init__(
        self,
        *,
        lexicon: dict[str, str] | None = None,
        mapping: dict[str, str] | None = None,
    ) -> None:
        self.lexicon = lexicon or {}
        self.raw_to_placeholder = mapping or {}
        self.counters: defaultdict[str, int] = defaultdict(int)
        self.replacements = 0
        self._seed_counters_from_mapping()

    def _seed_counters_from_mapping(self) -> None:
        for placeholder in self.raw_to_placeholder.values():
            match = re.fullmatch(r"\[([A-Z_]+)_(\d+)\]", placeholder)
            if not match:
                continue
            label, number = match.groups()
            self.counters[label] = max(self.counters[label], int(number))

    def redact_text(self, text: str) -> str:
        redacted = text

        for raw, label in sorted(self.lexicon.items(), key=lambda item: len(item[0]), reverse=True):
            if raw:
                redacted = self._replace_literal(redacted, raw, label)

        for label, pattern in PATTERNS:
            redacted = pattern.sub(lambda match: self.replace_match(match, label), redacted)

        for label, pattern in CONTEXTUAL_NUMBER_PATTERNS:
            redacted = pattern.sub(lambda match: self.replace_contextual_number(match, label), redacted)

        redacted = ID_CARD_CANDIDATE_PATTERN.sub(self.replace_id_card_candidate, redacted)

        return redacted

    def replace_match(self, match: re.Match[str], label: str) -> str:
        self.replacements += 1
        return self.placeholder(match.group(0), label)

    def replace_contextual_number(self, match: re.Match[str], label: str) -> str:
        self.replacements += 1
        return f"{match.group('prefix')}{self.placeholder(match.group('value'), label)}"

    def replace_id_card_candidate(self, match: re.Match[str]) -> str:
        value = match.group("value")
        if not is_probable_chinese_id_card(value):
            return value
        self.replacements += 1
        return self.placeholder(value, "ID_CARD")

    def _replace_literal(self, text: str, raw: str, label: str) -> str:
        if raw not in text:
            return text
        placeholder = self.placeholder(raw, label)
        count = text.count(raw)
        self.replacements += count
        return text.replace(raw, placeholder)

    def placeholder(self, raw: str, label: str) -> str:
        if raw in self.raw_to_placeholder:
            return self.raw_to_placeholder[raw]

        normalized_label = normalize_label(label)
        self.counters[normalized_label] += 1
        placeholder = f"[{normalized_label}_{self.counters[normalized_label]}]"
        self.raw_to_placeholder[raw] = placeholder
        return placeholder

    def stats(self, messages_seen: int) -> RedactionStats:
        return RedactionStats(
            messages_seen=messages_seen,
            replacements=self.replacements,
            placeholder_count=len(self.raw_to_placeholder),
        )


def normalize_label(label: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", label).strip("_").upper()
    return cleaned or "PRIVATE"


def is_probable_chinese_id_card(value: str) -> bool:
    normalized = value.upper()
    if normalized.startswith("3306"):
        return True
    if not re.fullmatch(r"\d{17}[\dX]", normalized):
        return False

    birth = normalized[6:14]
    try:
        birth_date = datetime.strptime(birth, "%Y%m%d")
    except ValueError:
        return False
    if birth_date.year < 1900 or birth_date.year > 2100:
        return False

    checksum = sum(int(digit) * weight for digit, weight in zip(normalized[:17], ID_CARD_CHECK_WEIGHTS))
    return ID_CARD_CHECK_CODES[checksum % 11] == normalized[-1]


def load_lexicon(path: Path | None) -> dict[str, str]:
    if path is None or not path.exists():
        return {}

    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, dict):
        return {str(raw): normalize_label(str(label)) for raw, label in data.items()}

    if isinstance(data, list):
        lexicon: dict[str, str] = {}
        for item in data:
            if not isinstance(item, dict):
                continue
            raw = item.get("raw")
            label = item.get("label", "PRIVATE")
            if raw:
                lexicon[str(raw)] = normalize_label(str(label))
        return lexicon

    raise ValueError("Lexicon must be a JSON object or list of {raw, label} items")


def load_mapping(path: Path | None) -> dict[str, str]:
    if path is None or not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, dict):
        raise ValueError("Redaction mapping must be a JSON object")
    return {str(raw): str(placeholder) for raw, placeholder in data.items()}


def write_mapping(path: Path | None, mapping: dict[str, str]) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(dict(sorted(mapping.items())), file, ensure_ascii=False, indent=2)
        file.write("\n")


def redact_message(message: CleanMessage, redactor: Redactor) -> CleanMessage:
    redacted_text = redactor.redact_text(message.text)
    updates: dict[str, str] = {"text": redacted_text}
    if message.transcript_text:
        updates["transcript_text"] = (
            redacted_text if message.transcript_text == message.text else redactor.redact_text(message.transcript_text)
        )
    return message.model_copy(update=updates)


def iter_messages_jsonl(path: Path) -> Iterable[CleanMessage]:
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if line:
                yield CleanMessage.model_validate_json(line)


def redact_messages_jsonl(input_path: Path, output_path: Path, redactor: Redactor) -> int:
    count = 0
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as output_file:
        for message in iter_messages_jsonl(input_path):
            redacted = redact_message(message, redactor)
            output_file.write(redacted.model_dump_json() + "\n")
            count += 1
    return count


def redact_sessions_json(input_path: Path, output_path: Path, redactor: Redactor) -> int:
    with input_path.open("r", encoding="utf-8") as file:
        sessions = SESSION_LIST_ADAPTER.validate_python(json.load(file))

    message_count = 0
    redacted_sessions: list[Session] = []
    for session in sessions:
        redacted_messages = [redact_message(message, redactor) for message in session.messages]
        message_count += len(redacted_messages)
        redacted_sessions.append(session.model_copy(update={"messages": redacted_messages}))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        file.write(SESSION_LIST_ADAPTER.dump_json(redacted_sessions, indent=2).decode("utf-8"))
        file.write("\n")
    return message_count


def main() -> None:
    parser = argparse.ArgumentParser(description="Redact cleaned WeChat relationship data before cloud API use.")
    parser.add_argument("--messages-input", type=Path, default=object_path("messages", "data/derived/messages.jsonl"))
    parser.add_argument("--messages-output", type=Path, default=object_path("messages_redacted", "data/derived/messages_redacted.jsonl"))
    parser.add_argument("--sessions-input", type=Path, default=object_path("sessions", "data/derived/sessions.json"))
    parser.add_argument("--sessions-output", type=Path, default=object_path("sessions_redacted", "data/derived/sessions_redacted.json"))
    parser.add_argument("--lexicon", type=Path, default=object_path("redaction_lexicon", "data/private/redaction_lexicon.json"))
    parser.add_argument("--mapping", type=Path, default=object_path("redaction_map", "data/private/redaction_map.json"))
    parser.add_argument("--skip-messages", action="store_true")
    parser.add_argument("--skip-sessions", action="store_true")
    args = parser.parse_args()

    redactor = Redactor(
        lexicon=load_lexicon(args.lexicon),
        mapping=load_mapping(args.mapping),
    )

    total_messages = 0
    if not args.skip_messages:
        total_messages += redact_messages_jsonl(args.messages_input, args.messages_output, redactor)
    if not args.skip_sessions:
        total_messages += redact_sessions_json(args.sessions_input, args.sessions_output, redactor)

    write_mapping(args.mapping, redactor.raw_to_placeholder)
    stats = redactor.stats(messages_seen=total_messages)
    print(stats.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
