from wechat_relationship_ai.agent.local_agent import (
    build_agent_task_from_messages,
    compact_chat_history,
)


def test_compact_chat_history_keeps_allowed_intermediate_outputs() -> None:
    messages = [
        {
            "role": "assistant",
            "content": "结果已放工作区。",
            "intermediate_outputs": [
                {
                    "type": "image_prompt",
                    "label": "图片生成提示词",
                    "content": "Fixture prompt retained for the next turn.",
                },
                {
                    "type": "tool_arguments",
                    "label": "工具参数",
                    "content": {"prompt": "should not be retained"},
                },
            ],
        }
    ]

    compact = compact_chat_history(messages)

    assert compact[0]["intermediate_outputs"] == [
        {
            "type": "image_prompt",
            "label": "图片生成提示词",
            "content": "Fixture prompt retained for the next turn.",
        }
    ]


def test_build_agent_task_includes_intermediate_outputs_context() -> None:
    task = build_agent_task_from_messages(
        [
            {
                "role": "assistant",
                "content": "结果已放工作区。",
                "intermediate_outputs": [
                    {
                        "type": "rag_queries",
                        "label": "RAG 检索词",
                        "content": {"queries": ["fixture query"], "query_count": 1},
                    },
                    {
                        "type": "image_prompt",
                        "label": "图片生成提示词",
                        "content": "Fixture prompt retained for the next turn.",
                    },
                ],
            },
            {"role": "user", "content": "刚才图片提示词是什么？"},
        ]
    )

    assert "Agent过程输出" in task
    assert "fixture query" in task
    assert "Fixture prompt retained for the next turn." in task
