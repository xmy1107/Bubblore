from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from wechat_relationship_ai.api import (
    app,
    enrich_message_with_raw_media,
    media_file_candidate,
    media_roots_for_kind,
    media_url_for_message,
)
from wechat_relationship_ai.services.object_paths import object_path


MEDIA_KINDS = {"emoji", "file", "image", "video", "voice"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit local media link coverage without printing chat content.")
    parser.add_argument("--sessions", default=str(object_path("sessions_redacted", "data/derived/sessions_redacted.json")))
    parser.add_argument(
        "--check-routes",
        action="store_true",
        help="Request one generated media route per kind and report only status/content-type/bytes.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sessions = json.loads(Path(args.sessions).read_text(encoding="utf-8"))
    totals = Counter()
    metadata = Counter()
    candidates = Counter()
    allowed = Counter()
    blocked = Counter()
    urls = Counter()
    sample_urls: dict[str, str] = {}

    for session in sessions:
        if not isinstance(session, dict):
            continue
        for message in session.get("messages", []):
            if not isinstance(message, dict):
                continue
            kind = str(message.get("kind") or "")
            if kind not in MEDIA_KINDS:
                continue
            totals[kind] += 1
            enriched_message = enrich_message_with_raw_media(message)
            if any(enriched_message.get(field) for field in ["media_path", "media_name", "media_url", "thumb_path"]):
                metadata[kind] += 1

            candidate = media_file_candidate(message)
            if candidate:
                candidates[kind] += 1
                if is_allowed_media_path(candidate, kind):
                    allowed[kind] += 1
                else:
                    blocked[kind] += 1

            url = media_url_for_message(message)
            if url:
                urls[kind] += 1
                sample_urls.setdefault(kind, url)

    report: dict[str, Any] = {
        "coverage": {
            kind: {
                "total": totals[kind],
                "metadata": metadata[kind],
                "candidate": candidates[kind],
                "allowed": allowed[kind],
                "blocked": blocked[kind],
                "url": urls[kind],
            }
            for kind in sorted(totals)
        }
    }
    if args.check_routes:
        report["route_samples"] = route_samples(sample_urls)
    print(json.dumps(report, ensure_ascii=False, indent=2))


def is_allowed_media_path(path: Path, kind: str) -> bool:
    resolved = path.resolve()
    for root in media_roots_for_kind(kind):
        try:
            resolved.relative_to(root.resolve())
        except ValueError:
            continue
        return True
    return False


def route_samples(sample_urls: dict[str, str]) -> dict[str, dict[str, Any]]:
    client = TestClient(app)
    samples: dict[str, dict[str, Any]] = {}
    for kind, url in sorted(sample_urls.items()):
        if url.startswith(("http://", "https://")):
            samples[kind] = {
                "status": "external",
                "content_type": "",
                "bytes": None,
            }
            continue
        response = client.get(url)
        samples[kind] = {
            "status": response.status_code,
            "content_type": response.headers.get("content-type", "").split(";")[0],
            "bytes": len(response.content),
        }
    return samples


if __name__ == "__main__":
    main()
