from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from wechat_relationship_ai.services.object_paths import object_path


ORG_SUFFIXES = ("大学", "学院", "中学", "小学", "公司", "医院", "实验室", "工作室")
PLACE_SUFFIXES = ("小区", "校区", "宿舍", "食堂", "商场", "广场", "公园", "地铁站", "机场", "车站")


def iter_texts(path: Path):
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            text = item.get("text")
            if isinstance(text, str):
                yield text


def collect_candidates(messages_path: Path, min_count: int) -> dict[str, list[dict[str, object]]]:
    counters: dict[str, Counter[str]] = {
        "ORG": Counter(),
        "PLACE": Counter(),
        "ACCOUNT": Counter(),
    }

    suffix_pattern = "|".join(map(re.escape, ORG_SUFFIXES + PLACE_SUFFIXES))
    named_chunk_pattern = re.compile(rf"[\u4e00-\u9fffA-Za-z0-9]{{2,16}}(?:{suffix_pattern})")
    account_pattern = re.compile(r"(?i)(?<![A-Za-z0-9_])wxid_[a-z0-9_]{6,}(?![A-Za-z0-9_])")

    for text in iter_texts(messages_path):
        for match in named_chunk_pattern.finditer(text):
            candidate = trim_candidate(match.group(0))
            if candidate.endswith(ORG_SUFFIXES):
                counters["ORG"][candidate] += 1
            elif candidate.endswith(PLACE_SUFFIXES):
                counters["PLACE"][candidate] += 1

        for match in account_pattern.finditer(text):
            counters["ACCOUNT"][match.group(0)] += 1

    return {
        label: [
            {"raw": raw, "label": label, "count": count}
            for raw, count in counter.most_common()
            if count >= min_count and not is_bad_candidate(raw)
        ]
        for label, counter in counters.items()
    }


def trim_candidate(value: str) -> str:
    return value.strip("，。！？、,.!?：:；;（）()[]【】「」“”\"'")


def is_bad_candidate(value: str) -> bool:
    if len(value) < 2:
        return True
    if value.startswith("[") and value.endswith("]"):
        return True
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate local redaction lexicon candidates for manual review.")
    parser.add_argument("--messages", type=Path, default=object_path("messages", "data/derived/messages.jsonl"))
    parser.add_argument(
        "--output",
        type=Path,
        default=object_path("redaction_lexicon", "data/private/redaction_lexicon.json").with_name(
            "redaction_lexicon.candidates.json"
        ),
    )
    parser.add_argument("--min-count", type=int, default=2)
    args = parser.parse_args()

    candidates = collect_candidates(args.messages, args.min_count)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as file:
        json.dump(candidates, file, ensure_ascii=False, indent=2)
        file.write("\n")

    print(
        json.dumps(
            {
                "output": str(args.output),
                "counts": {label: len(items) for label, items in candidates.items()},
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
