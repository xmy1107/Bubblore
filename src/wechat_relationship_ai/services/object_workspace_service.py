from __future__ import annotations

import json
import os
import re
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from wechat_relationship_ai.domain.relationship_profile import (
    RelationshipProfile,
    normalize_relationship_type,
    profile_for_type,
    write_relationship_profile,
)
from wechat_relationship_ai.infrastructure.env import update_env_file
from wechat_relationship_ai.ingestion.voice_transcripts import local_id_from_voice_filename
from wechat_relationship_ai.privacy.redact import normalize_label


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OBJECT_ROOT = Path("data/objects")
CURRENT_OBJECT_FILENAME = "current_object.json"
ACTIVE_OBJECT_ENV = "WECHAT_AI_ACTIVE_OBJECT_ID"

PIPELINE_STEP_ORDER = [
    "relationship_profile",
    "preprocess",
    "redact",
    "analyze_fast",
    "audit_fast",
    "select_lowfreq_candidates",
    "analyze_lowfreq",
    "audit_lowfreq",
    "build_summary",
    "merge_lowfreq_events",
    "build_search_index",
    "build_vector_index",
]

PIPELINE_STEP_LABELS = {
    "relationship_profile": "生成关系配置",
    "preprocess": "预处理聊天",
    "redact": "脱敏",
    "analyze_fast": "快速分析",
    "audit_fast": "审计快速分析",
    "select_lowfreq_candidates": "筛选低频候选",
    "analyze_lowfreq": "低频分析",
    "audit_lowfreq": "审计低频分析",
    "build_summary": "构建摘要",
    "merge_lowfreq_events": "合并低频事件",
    "build_search_index": "构建关键词索引",
    "build_vector_index": "构建向量索引",
}

REDACTION_LABEL_ALIASES = {
    "姓名": "PERSON",
    "名字": "PERSON",
    "地址": "ADDRESS",
    "地点": "ADDRESS",
    "银行卡号": "BANK_CARD",
    "银行卡": "BANK_CARD",
    "手机号": "PHONE",
    "手机": "PHONE",
    "电话": "PHONE",
    "身份证": "ID_CARD",
    "身份证号": "ID_CARD",
    "微信号": "WECHAT_ID",
    "微信": "WECHAT_ID",
    "其他": "PRIVATE",
}


@dataclass(frozen=True)
class ObjectPaths:
    root: Path
    manifest: Path
    status: Path
    source_dir: Path
    private_dir: Path
    derived_dir: Path
    data_json: Path
    transcripts_jsonl: Path
    redaction_lexicon: Path
    redaction_map: Path
    relationship_profile: Path
    messages: Path
    sessions: Path
    messages_redacted: Path
    sessions_redacted: Path
    fast_analysis: Path
    checkpoints_fast: Path
    llm_raw_fast: Path
    lowfreq_candidates: Path
    lowfreq_analysis: Path
    llm_raw_lowfreq: Path
    summary: Path
    merged_lowfreq_events: Path
    llm_raw_lowfreq_merge: Path
    search_index: Path
    vector_index: Path
    pk_sessions: Path
    agent_runs: Path
    agent_artifacts: Path
    llm_raw_pk: Path
    llm_raw_agent: Path
    llm_raw_personality_agent: Path
    generated_images: Path


def object_root_from_env() -> Path:
    return Path(os.environ.get("WECHAT_AI_OBJECT_ROOT", DEFAULT_OBJECT_ROOT))


def current_object_record(root: Path | None = None) -> dict[str, Any] | None:
    path = (root or object_root_from_env()) / CURRENT_OBJECT_FILENAME
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def current_object_paths(root: Path | None = None) -> ObjectPaths | None:
    service = (
        ObjectWorkspaceService(root=root, persist_env=False, use_env_active=True)
        if root is not None
        else ObjectWorkspaceService()
    )
    object_id = service.active_object_id()
    if not object_id:
        return None
    try:
        return service.paths_for_object(object_id)
    except ValueError:
        return None


class ObjectWorkspaceService:
    def __init__(
        self,
        *,
        root: Path | None = None,
        project_root: Path | None = None,
        persist_env: bool | None = None,
        use_env_active: bool | None = None,
    ) -> None:
        self.root = Path(root or object_root_from_env())
        self.project_root = Path(project_root or PROJECT_ROOT)
        self.persist_env = bool(root is None) if persist_env is None else persist_env
        self.use_env_active = self.persist_env if use_env_active is None else use_env_active

    def list_objects(self) -> dict[str, Any]:
        objects = []
        active_id = self.active_object_id()
        if self.root.exists():
            for manifest_path in sorted(self.root.glob("*/object.json")):
                try:
                    manifest = self._read_json(manifest_path)
                except ValueError:
                    continue
                manifest["active"] = manifest.get("object_id") == active_id
                object_id = str(manifest.get("object_id") or "")
                try:
                    manifest["pipeline"] = self.pipeline_status(object_id)
                except ValueError:
                    pass
                objects.append(manifest)
        return {
            "active_object_id": active_id,
            "active_source": self.active_object_source(),
            "object_root": str(self.root),
            "objects": objects,
            "steps": self.step_definitions(),
        }

    def active_object(self) -> dict[str, Any] | None:
        object_id = self.active_object_id()
        if not object_id:
            return None
        try:
            return self.object_detail(object_id)
        except ValueError:
            return None

    def active_object_id(self) -> str | None:
        if self.use_env_active:
            env_object_id = safe_object_id(os.environ.get(ACTIVE_OBJECT_ENV, ""))
            if env_object_id and (self.root / env_object_id / "object.json").exists():
                return env_object_id
        record = current_object_record(self.root)
        object_id = str((record or {}).get("object_id") or "").strip()
        if object_id and (self.root / safe_object_id(object_id) / "object.json").exists():
            return object_id
        return None

    def active_object_source(self) -> str | None:
        env_object_id = safe_object_id(os.environ.get(ACTIVE_OBJECT_ENV, ""))
        if self.use_env_active and env_object_id and (self.root / env_object_id / "object.json").exists():
            return ".env"
        record = current_object_record(self.root)
        object_id = str((record or {}).get("object_id") or "").strip()
        return CURRENT_OBJECT_FILENAME if object_id and (self.root / safe_object_id(object_id) / "object.json").exists() else None

    def create_object(self, payload: dict[str, Any]) -> dict[str, Any]:
        relationship_type = normalize_relationship_type(str(payload.get("relationship_type") or "romantic"))
        self_name = clean_display_name(payload.get("self_name"), fallback="自己")
        opponent_name = clean_display_name(payload.get("opponent_name"), fallback="对方")
        chat_text = str(payload.get("chat_json_text") or "")
        transcript_text = str(payload.get("transcripts_jsonl_text") or "")
        redaction_entries = payload.get("redaction_entries")

        chat_meta = validate_chat_json_text(chat_text)
        transcript_meta = validate_transcripts_jsonl_text(transcript_text) if transcript_text.strip() else {
            "line_count": 0,
            "matched_local_id_count": 0,
        }
        lexicon = build_redaction_lexicon(redaction_entries if isinstance(redaction_entries, list) else [])

        object_id = self._unique_object_id(opponent_name)
        paths = self.paths_for_object(object_id)
        paths.source_dir.mkdir(parents=True, exist_ok=True)
        paths.private_dir.mkdir(parents=True, exist_ok=True)
        paths.derived_dir.mkdir(parents=True, exist_ok=True)

        paths.data_json.write_text(chat_text, encoding="utf-8")
        if transcript_text.strip():
            paths.transcripts_jsonl.write_text(transcript_text.rstrip() + "\n", encoding="utf-8")
        elif paths.transcripts_jsonl.exists():
            paths.transcripts_jsonl.unlink()
        paths.redaction_lexicon.write_text(json.dumps(lexicon, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        now = iso_now()
        manifest = {
            "object_id": object_id,
            "display_name": opponent_name,
            "self_name": self_name,
            "opponent_name": opponent_name,
            "relationship_type": relationship_type,
            "created_at": now,
            "updated_at": now,
            "paths": self.public_paths(paths),
            "import_meta": {
                "chat": chat_meta,
                "transcripts": transcript_meta,
                "redaction_entry_count": len(lexicon),
            },
        }
        self._write_json(paths.manifest, manifest)
        self._write_json(paths.status, {"object_id": object_id, "steps": self._initial_steps(), "updated_at": now})
        self.activate_object(object_id)
        return self.object_detail(object_id)

    def object_detail(self, object_id: str) -> dict[str, Any]:
        paths = self.paths_for_object(object_id)
        manifest = self._read_json(paths.manifest)
        manifest["active"] = manifest.get("object_id") == self.active_object_id()
        manifest["active_source"] = self.active_object_source() if manifest["active"] else None
        manifest["object_root"] = str(self.root)
        manifest["pipeline"] = self.pipeline_status(object_id)
        return manifest

    def activate_object(self, object_id: str) -> dict[str, Any]:
        paths = self.paths_for_object(object_id)
        if not paths.manifest.exists():
            raise ValueError(f"对象不存在: {object_id}")
        self.root.mkdir(parents=True, exist_ok=True)
        record = {"object_id": object_id, "activated_at": iso_now()}
        self._write_json(self.root / CURRENT_OBJECT_FILENAME, record)
        if self.persist_env:
            update_env_file({ACTIVE_OBJECT_ENV: object_id})
        return self.object_detail(object_id)

    def pipeline_status(self, object_id: str) -> dict[str, Any]:
        paths = self.paths_for_object(object_id)
        if not paths.manifest.exists():
            raise ValueError(f"对象不存在: {object_id}")
        try:
            status = self._read_json(paths.status)
        except ValueError:
            status = {"object_id": object_id, "steps": self._initial_steps(), "updated_at": iso_now()}
        raw_steps = status.get("steps") if isinstance(status.get("steps"), dict) else {}
        steps = self._initial_steps()
        for step_id, value in raw_steps.items():
            if step_id in steps and isinstance(value, dict):
                steps[step_id].update(value)
        for step_id, step in steps.items():
            if step.get("status") in {"running", "failed"}:
                continue
            if self._step_output_exists(paths, step_id):
                step["status"] = "completed"
                step.setdefault("completed_at", None)
        status["steps"] = steps
        status["step_order"] = PIPELINE_STEP_ORDER
        status["updated_at"] = status.get("updated_at") or iso_now()
        return status

    def run_step(self, object_id: str, step_id: str) -> dict[str, Any]:
        if step_id not in PIPELINE_STEP_ORDER:
            raise ValueError(f"未知步骤: {step_id}")
        paths = self.paths_for_object(object_id)
        manifest = self._read_json(paths.manifest)
        status = self.pipeline_status(object_id)
        self._mark_step(paths, status, step_id, "running")
        started = time.monotonic()
        try:
            if step_id == "relationship_profile":
                self._write_relationship_profile_step(paths, manifest)
                command: list[str] = []
                stdout = ""
                stderr = ""
            else:
                command = self._command_for_step(paths, manifest, step_id)
                result = subprocess.run(
                    command,
                    cwd=self.project_root,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                stdout = result.stdout
                stderr = result.stderr
                if result.returncode != 0:
                    raise RuntimeError((stderr or stdout or f"步骤失败: {step_id}").strip())
            elapsed_ms = int((time.monotonic() - started) * 1000)
            self._mark_step(
                paths,
                self.pipeline_status(object_id),
                step_id,
                "completed",
                command=command,
                output_tail=tail_text(stdout),
                error=None,
                elapsed_ms=elapsed_ms,
            )
        except Exception as exc:
            elapsed_ms = int((time.monotonic() - started) * 1000)
            self._mark_step(
                paths,
                self.pipeline_status(object_id),
                step_id,
                "failed",
                error=tail_text(str(exc)),
                elapsed_ms=elapsed_ms,
            )
            raise
        if step_id in {"build_summary", "merge_lowfreq_events", "build_search_index", "build_vector_index"}:
            self.activate_object(object_id)
        return self.pipeline_status(object_id)

    def run_all(self, object_id: str) -> dict[str, Any]:
        status = self.pipeline_status(object_id)
        for step_id in PIPELINE_STEP_ORDER:
            step = status["steps"][step_id]
            if step.get("status") == "completed":
                continue
            status = self.run_step(object_id, step_id)
        return status

    def step_definitions(self) -> list[dict[str, str]]:
        return [{"step_id": step_id, "label": PIPELINE_STEP_LABELS[step_id]} for step_id in PIPELINE_STEP_ORDER]

    def paths_for_object(self, object_id: str) -> ObjectPaths:
        safe = safe_object_id(object_id)
        if not safe:
            raise ValueError("object_id is required")
        root = self.root / safe
        derived = root / "derived"
        analysis = derived / "analysis"
        rag = derived / "rag"
        private = root / "private"
        return ObjectPaths(
            root=root,
            manifest=root / "object.json",
            status=root / "pipeline_status.json",
            source_dir=root / "source",
            private_dir=private,
            derived_dir=derived,
            data_json=root / "source" / "data.json",
            transcripts_jsonl=root / "source" / "voice_transcriptions.jsonl",
            redaction_lexicon=private / "redaction_lexicon.json",
            redaction_map=private / "redaction_map.json",
            relationship_profile=derived / "relationship_profile.json",
            messages=derived / "messages.jsonl",
            sessions=derived / "sessions.json",
            messages_redacted=derived / "messages_redacted.jsonl",
            sessions_redacted=derived / "sessions_redacted.json",
            fast_analysis=analysis / "fast_session_results.jsonl",
            checkpoints_fast=derived / "checkpoints_fast",
            llm_raw_fast=derived / "llm_raw_fast",
            lowfreq_candidates=analysis / "fast_deep_candidates.json",
            lowfreq_analysis=analysis / "lowfreq_results.jsonl",
            llm_raw_lowfreq=derived / "llm_raw_lowfreq",
            summary=analysis / "analysis_summary.json",
            merged_lowfreq_events=analysis / "merged_lowfreq_events.json",
            llm_raw_lowfreq_merge=derived / "llm_raw_lowfreq_merge",
            search_index=rag / "search_index.json",
            vector_index=rag / "vector_index.jsonl",
            pk_sessions=derived / "pk_sessions",
            agent_runs=derived / "agent_runs",
            agent_artifacts=derived / "agent_artifacts",
            llm_raw_pk=derived / "llm_raw_pk",
            llm_raw_agent=derived / "llm_raw_agent",
            llm_raw_personality_agent=derived / "llm_raw_personality_agent",
            generated_images=derived / "generated_images",
        )

    def public_paths(self, paths: ObjectPaths) -> dict[str, str]:
        return {
            "root": str(paths.root),
            "data_json": str(paths.data_json),
            "transcripts_jsonl": str(paths.transcripts_jsonl),
            "redaction_lexicon": str(paths.redaction_lexicon),
            "relationship_profile": str(paths.relationship_profile),
            "summary": str(paths.summary),
            "search_index": str(paths.search_index),
            "vector_index": str(paths.vector_index),
            "pk_sessions": str(paths.pk_sessions),
            "agent_runs": str(paths.agent_runs),
            "agent_artifacts": str(paths.agent_artifacts),
        }

    def _unique_object_id(self, display_name: str) -> str:
        base = safe_object_id(display_name) or "object"
        candidate = base
        counter = 2
        while (self.root / candidate).exists():
            candidate = f"{base}-{counter}"
            counter += 1
        return candidate

    def _initial_steps(self) -> dict[str, dict[str, Any]]:
        return {
            step_id: {
                "step_id": step_id,
                "label": PIPELINE_STEP_LABELS[step_id],
                "status": "pending",
            }
            for step_id in PIPELINE_STEP_ORDER
        }

    def _mark_step(
        self,
        paths: ObjectPaths,
        status: dict[str, Any],
        step_id: str,
        step_status: str,
        **extra: Any,
    ) -> None:
        steps = status.get("steps") if isinstance(status.get("steps"), dict) else self._initial_steps()
        step = steps.get(step_id) or {"step_id": step_id, "label": PIPELINE_STEP_LABELS.get(step_id, step_id)}
        step["status"] = step_status
        step["updated_at"] = iso_now()
        if step_status == "running":
            step["started_at"] = step["updated_at"]
            step.pop("error", None)
        if step_status == "completed":
            step["completed_at"] = step["updated_at"]
            step.pop("error", None)
        if extra.get("error") is not None:
            step["error"] = extra["error"]
        for key, value in extra.items():
            if value is not None and key != "error":
                step[key] = value
        steps[step_id] = step
        status["object_id"] = paths.root.name
        status["steps"] = steps
        status["updated_at"] = iso_now()
        self._write_json(paths.status, status)

    def _write_relationship_profile_step(self, paths: ObjectPaths, manifest: dict[str, Any]) -> None:
        relationship_type = str(manifest.get("relationship_type") or "romantic")
        base = profile_for_type(relationship_type)
        self_name = str(manifest.get("self_name") or base.participant_a_label)
        opponent_name = str(manifest.get("opponent_name") or base.participant_b_label)
        profile = RelationshipProfile(
            relationship_type=base.relationship_type,
            relationship_label=base.relationship_label,
            participant_a_label=self_name,
            participant_b_label=opponent_name,
            participant_a_role=self_name,
            participant_b_role=opponent_name,
            closeness_metric_label=base.closeness_metric_label,
            closeness_metric_description=base.closeness_metric_description,
            support_score_negative_label=self_name,
            support_score_positive_label=opponent_name,
            argument_label=base.argument_label,
            prompt_context=base.prompt_context,
        )
        write_relationship_profile(profile, paths.relationship_profile)

    def _command_for_step(self, paths: ObjectPaths, manifest: dict[str, Any], step_id: str) -> list[str]:
        python = ["uv", "run", "python", "-m"]
        if step_id == "preprocess":
            return [
                *python,
                "wechat_relationship_ai.ingestion.preprocess",
                "--data",
                str(paths.data_json),
                "--transcripts",
                str(paths.transcripts_jsonl),
                "--messages-output",
                str(paths.messages),
                "--sessions-output",
                str(paths.sessions),
            ]
        if step_id == "redact":
            return [
                *python,
                "wechat_relationship_ai.privacy.redact",
                "--messages-input",
                str(paths.messages),
                "--messages-output",
                str(paths.messages_redacted),
                "--sessions-input",
                str(paths.sessions),
                "--sessions-output",
                str(paths.sessions_redacted),
                "--lexicon",
                str(paths.redaction_lexicon),
                "--mapping",
                str(paths.redaction_map),
            ]
        if step_id == "analyze_fast":
            return [
                *python,
                "wechat_relationship_ai.analysis.analyze_sessions",
                "--sessions",
                str(paths.sessions_redacted),
                "--output",
                str(paths.fast_analysis),
                "--checkpoint-dir",
                str(paths.checkpoints_fast),
                "--raw-output-dir",
                str(paths.llm_raw_fast),
                "--result-profile",
                "fast",
                "--relationship-profile",
                str(paths.relationship_profile),
                "--batch-size",
                os.environ.get("FAST_BATCH_SIZE", "20"),
                "--max-messages-per-session",
                "30",
                "--max-text-chars-per-message",
                "80",
                "--resume",
            ]
        if step_id == "audit_fast":
            return [
                *python,
                "wechat_relationship_ai.audit.audit_fast_analysis",
                "--sessions",
                str(paths.sessions_redacted),
                "--analysis",
                str(paths.fast_analysis),
                "--raw-output-dir",
                str(paths.llm_raw_fast),
            ]
        if step_id == "select_lowfreq_candidates":
            return [
                *python,
                "wechat_relationship_ai.analysis.select_fast_deep_candidates",
                "--analysis",
                str(paths.fast_analysis),
                "--output",
                str(paths.lowfreq_candidates),
            ]
        if step_id == "analyze_lowfreq":
            return [
                *python,
                "wechat_relationship_ai.analysis.analyze_lowfreq_candidates",
                "--sessions",
                str(paths.sessions_redacted),
                "--candidates",
                str(paths.lowfreq_candidates),
                "--output",
                str(paths.lowfreq_analysis),
                "--raw-output-dir",
                str(paths.llm_raw_lowfreq),
                "--batch-size",
                os.environ.get("LOWFREQ_BATCH_SIZE", "5"),
                "--context-radius",
                os.environ.get("CONTEXT_RADIUS", "0"),
                "--relationship-profile",
                str(paths.relationship_profile),
                "--resume",
            ]
        if step_id == "audit_lowfreq":
            return [
                *python,
                "wechat_relationship_ai.audit.audit_lowfreq_analysis",
                "--sessions",
                str(paths.sessions_redacted),
                "--analysis",
                str(paths.lowfreq_analysis),
                "--raw-output-dir",
                str(paths.llm_raw_lowfreq),
            ]
        if step_id == "build_summary":
            return [
                *python,
                "wechat_relationship_ai.analysis.build_analysis_summary",
                "--fast-analysis",
                str(paths.fast_analysis),
                "--lowfreq-analysis",
                str(paths.lowfreq_analysis),
                "--sessions",
                str(paths.sessions_redacted),
                "--output",
                str(paths.summary),
                "--relationship-profile",
                str(paths.relationship_profile),
            ]
        if step_id == "merge_lowfreq_events":
            return [
                *python,
                "wechat_relationship_ai.analysis.merge_lowfreq_events",
                "--summary",
                str(paths.summary),
                "--output",
                str(paths.merged_lowfreq_events),
                "--summary-output",
                str(paths.summary),
                "--raw-output-dir",
                str(paths.llm_raw_lowfreq_merge),
                "--relationship-profile",
                str(paths.relationship_profile),
                "--provider",
                "auto",
            ]
        if step_id == "build_search_index":
            return [
                *python,
                "wechat_relationship_ai.rag.search_index",
                "--summary",
                str(paths.summary),
                "--output",
                str(paths.search_index),
            ]
        if step_id == "build_vector_index":
            return [
                *python,
                "wechat_relationship_ai.rag.vector_rag",
                "build",
                "--model",
                os.environ.get("WECHAT_AI_EMBEDDING_MODEL", "hashing"),
                "--sessions",
                str(paths.sessions_redacted),
                "--messages",
                str(paths.messages_redacted),
                "--summary",
                str(paths.summary),
                "--output",
                str(paths.vector_index),
            ]
        raise ValueError(f"未知步骤: {step_id}")

    def _step_output_exists(self, paths: ObjectPaths, step_id: str) -> bool:
        output = {
            "relationship_profile": paths.relationship_profile,
            "preprocess": paths.sessions,
            "redact": paths.sessions_redacted,
            "analyze_fast": paths.fast_analysis,
            "audit_fast": paths.fast_analysis,
            "select_lowfreq_candidates": paths.lowfreq_candidates,
            "analyze_lowfreq": paths.lowfreq_analysis,
            "audit_lowfreq": paths.lowfreq_analysis,
            "build_summary": paths.summary,
            "merge_lowfreq_events": paths.merged_lowfreq_events,
            "build_search_index": paths.search_index,
            "build_vector_index": paths.vector_index,
        }.get(step_id)
        return bool(output and output.exists())

    def _read_json(self, path: Path) -> dict[str, Any]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"无法读取 JSON: {path}") from exc
        if not isinstance(payload, dict):
            raise ValueError(f"JSON 必须是对象: {path}")
        return payload

    def _write_json(self, path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def validate_chat_json_text(text: str) -> dict[str, Any]:
    if not text.strip():
        raise ValueError("聊天 JSON 文件不能为空")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"聊天 JSON 不是完整有效 JSON: line {exc.lineno} column {exc.colno}") from exc
    if not isinstance(payload, dict):
        raise ValueError("聊天 JSON 顶层必须是对象")
    messages = payload.get("messages")
    if not isinstance(messages, list) or not messages:
        raise ValueError("聊天 JSON 顶层必须包含非空 messages 数组")
    sample_count = 0
    for index, message in enumerate(messages[:50], start=1):
        if not isinstance(message, dict):
            raise ValueError(f"messages 第 {index} 项必须是对象")
        for key in ("localId", "formattedTime", "isSend", "content"):
            if key not in message:
                raise ValueError(f"messages 第 {index} 项缺少字段: {key}")
        if message.get("isSend") not in {0, 1}:
            raise ValueError(f"messages 第 {index} 项 isSend 必须是 0 或 1")
        try:
            datetime.strptime(str(message.get("formattedTime")), "%Y-%m-%d %H:%M:%S")
        except ValueError as exc:
            raise ValueError(f"messages 第 {index} 项 formattedTime 必须是 YYYY-MM-DD HH:MM:SS") from exc
        sample_count += 1
    return {"message_count": len(messages), "validated_sample_count": sample_count}


def validate_transcripts_jsonl_text(text: str) -> dict[str, Any]:
    line_count = 0
    matched_local_id_count = 0
    for index, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        line_count += 1
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"语音转写 JSONL 第 {index} 行不是有效 JSON") from exc
        if not isinstance(payload, dict):
            raise ValueError(f"语音转写 JSONL 第 {index} 行必须是对象")
        filename = str(payload.get("filename") or "").strip()
        if not filename:
            raise ValueError(f"语音转写 JSONL 第 {index} 行缺少 filename")
        if "text" not in payload:
            raise ValueError(f"语音转写 JSONL 第 {index} 行缺少 text")
        if local_id_from_voice_filename(filename) is None:
            raise ValueError(f"语音转写 JSONL 第 {index} 行 filename 无法解析 localId")
        matched_local_id_count += 1
    if line_count == 0:
        raise ValueError("语音转写 JSONL 文件不能为空")
    return {"line_count": line_count, "matched_local_id_count": matched_local_id_count}


def build_redaction_lexicon(entries: list[Any]) -> dict[str, str]:
    lexicon: dict[str, str] = {}
    for item in entries:
        if not isinstance(item, dict):
            continue
        raw = str(item.get("raw") or "").strip()
        if not raw:
            continue
        label_text = str(item.get("label") or "PRIVATE").strip()
        lexicon[raw] = normalize_label(REDACTION_LABEL_ALIASES.get(label_text, label_text))
    return lexicon


def safe_object_id(value: str) -> str:
    text = str(value or "").strip()
    text = re.sub(r"[\\/:*?\"<>|\s]+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip(".-")
    return text[:80]


def clean_display_name(value: Any, *, fallback: str) -> str:
    text = str(value or "").strip()
    return text[:40] if text else fallback


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def tail_text(value: str, *, max_chars: int = 4000) -> str:
    text = str(value or "").strip()
    return text[-max_chars:] if len(text) > max_chars else text
