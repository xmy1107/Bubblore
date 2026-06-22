from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator


def iter_weflow_messages(
    path: Path,
    *,
    limit: int | None = None,
    max_lines: int | None = None,
) -> Iterator[dict[str, Any]]:
    """Stream message objects from a WeFlow data.json file.

    This avoids loading the full private export during sample validation. When
    max_lines is set, reading stops at that line boundary even if fewer than
    limit messages were found.
    """

    state = "find_messages_key"
    in_object = False
    in_string = False
    escape = False
    depth = 0
    buffer: list[str] = []
    yielded = 0

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if max_lines is not None and line_number > max_lines:
                return

            index = 0
            while index < len(line):
                if state == "find_messages_key":
                    key_index = line.find('"messages"', index)
                    if key_index == -1:
                        break
                    index = key_index + len('"messages"')
                    state = "find_messages_array"

                if state == "find_messages_array":
                    array_index = line.find("[", index)
                    if array_index == -1:
                        break
                    index = array_index + 1
                    state = "in_messages_array"

                if state != "in_messages_array":
                    index += 1
                    continue

                char = line[index]
                index += 1

                if not in_object:
                    if char == "{":
                        in_object = True
                        in_string = False
                        escape = False
                        depth = 1
                        buffer = ["{"]
                    elif char == "]":
                        return
                    continue

                buffer.append(char)

                if in_string:
                    if escape:
                        escape = False
                    elif char == "\\":
                        escape = True
                    elif char == '"':
                        in_string = False
                    continue

                if char == '"':
                    in_string = True
                elif char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                    if depth == 0:
                        yield json.loads("".join(buffer))
                        yielded += 1
                        if limit is not None and yielded >= limit:
                            return
                        in_object = False
                        buffer = []
