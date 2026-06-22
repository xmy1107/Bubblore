from __future__ import annotations

import argparse

from wechat_relationship_ai.analysis.analysis_prompt import build_analysis_system_prompt, build_analysis_user_content
from wechat_relationship_ai.infrastructure.llm_client import DeepSeekClient
from wechat_relationship_ai.domain.schemas import AnalysisResult


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Smoke test cloud JSON output against AnalysisResult schema.")
    parser.add_argument("--provider", choices=["deepseek", "autocode", "auto"], default=None)
    parser.add_argument("--model", default=None, help="Override provider model for this request.")
    parser.add_argument("--raw-output-dir", default="data/derived/llm_raw", help="Ignored local dir for raw responses.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sessions = [
        {
            "session_id": 1,
            "start_time": "2026-01-01T09:00:00",
            "end_time": "2026-01-01T09:05:00",
            "message_count": 2,
            "messages": [
                {
                    "message_id": "m1",
                    "time": "2026-01-01T09:00:00",
                    "sender": "USER_A",
                    "kind": "text",
                    "text": "早安，今天出门记得带伞。",
                    "evidence_ref": "m1",
                },
                {
                    "message_id": "m2",
                    "time": "2026-01-01T09:05:00",
                    "sender": "USER_B",
                    "kind": "text",
                    "text": "收到，你也别太累。",
                    "evidence_ref": "m2",
                },
            ],
        }
    ]

    client = DeepSeekClient(provider=args.provider, model=args.model, raw_output_dir=args.raw_output_dir)
    result = client.complete_json(
        system_prompt=build_analysis_system_prompt(),
        user_content=build_analysis_user_content(sessions=sessions, batch_id="smoke"),
        response_model=AnalysisResult,
        request_id="smoke_analysis_v1",
    )
    print(result.model_dump_json(indent=2, exclude_none=True))


if __name__ == "__main__":
    main()
