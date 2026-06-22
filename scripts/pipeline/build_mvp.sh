#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'USAGE'
Build the local MVP artifacts from WeFlow export data.

Default inputs:
  data/objects/<active-object>/source/data.json
  data/objects/<active-object>/source/voice_transcriptions.jsonl  # optional
  data/objects/<active-object>/private/redaction_lexicon.json
  .env

Default outputs:
  data/objects/<active-object>/derived/relationship_profile.json
  data/objects/<active-object>/derived/messages_redacted.jsonl
  data/objects/<active-object>/derived/sessions_redacted.json
  data/objects/<active-object>/derived/analysis/fast_session_results.jsonl
  data/objects/<active-object>/derived/analysis/lowfreq_results.jsonl
  data/objects/<active-object>/derived/analysis/analysis_summary.json
  data/objects/<active-object>/derived/rag/search_index.json
  data/objects/<active-object>/derived/rag/vector_index.jsonl
  web/dist/index.html

Usage:
  bash scripts/pipeline/build_mvp.sh [options]

Options:
  --relationship-type TYPE
                          Relationship branch to write before analysis: friends or romantic.
                          Required unless WECHAT_AI_RELATIONSHIP_TYPE is set.
  --relationship-profile TYPE
                          Deprecated alias for --relationship-type.
  --object-id ID            Build artifacts for data/objects/ID. Defaults to
                          WECHAT_AI_ACTIVE_OBJECT_ID or data/objects/current_object.json.
  --allow-empty-lexicon     Continue when the object's redaction lexicon is missing.
  --skip-llm                Stop after preprocessing and redaction.
  --fresh                   Remove previous generated analysis/search/RAG outputs before running.
  --serve                   Start the FastAPI dashboard after building.
  -h, --help                Show this help.

Environment overrides:
  WECHAT_AI_DATA_PATH
  WECHAT_AI_TRANSCRIPTS_PATH
  WECHAT_AI_OBJECT_ROOT
  WECHAT_AI_ACTIVE_OBJECT_ID
  WECHAT_AI_RELATIONSHIP_TYPE
  WECHAT_AI_RELATIONSHIP_PROFILE_PATH
  WECHAT_AI_REDACTION_LEXICON_PATH
  WECHAT_AI_EMBEDDING_MODEL
  FAST_BATCH_SIZE
  LOWFREQ_BATCH_SIZE
  CONTEXT_RADIUS
USAGE
}

ALLOW_EMPTY_LEXICON=0
SKIP_LLM=0
FRESH=0
SERVE=0
RELATIONSHIP_TYPE="${WECHAT_AI_RELATIONSHIP_TYPE:-}"
OBJECT_ID="${WECHAT_AI_ACTIVE_OBJECT_ID:-}"
OBJECT_ROOT="${WECHAT_AI_OBJECT_ROOT:-data/objects}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --relationship-type)
      if [[ $# -lt 2 ]]; then
        echo "--relationship-type requires friends or romantic" >&2
        exit 2
      fi
      RELATIONSHIP_TYPE="$2"
      shift
      ;;
    --relationship-profile)
      if [[ $# -lt 2 ]]; then
        echo "--relationship-profile requires friends or romantic" >&2
        exit 2
      fi
      RELATIONSHIP_TYPE="$2"
      shift
      ;;
    --allow-empty-lexicon)
      ALLOW_EMPTY_LEXICON=1
      ;;
    --object-id)
      if [[ $# -lt 2 ]]; then
        echo "--object-id requires an object folder id" >&2
        exit 2
      fi
      OBJECT_ID="$2"
      shift
      ;;
    --skip-llm)
      SKIP_LLM=1
      ;;
    --fresh)
      FRESH=1
      ;;
    --serve)
      SERVE=1
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
  shift
done

if [[ -z "$OBJECT_ID" && -f "$OBJECT_ROOT/current_object.json" ]]; then
  OBJECT_ID="$(uv run python - "$OBJECT_ROOT/current_object.json" <<'PY'
import json
import sys
from pathlib import Path

try:
    payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
except Exception:
    payload = {}
print(str(payload.get("object_id") or "").strip())
PY
)"
fi

if [[ -z "$OBJECT_ID" ]]; then
  echo "Choose object first: --object-id ID or set WECHAT_AI_ACTIVE_OBJECT_ID" >&2
  exit 2
fi

OBJECT_DIR="$OBJECT_ROOT/$OBJECT_ID"
SOURCE_DIR="$OBJECT_DIR/source"
PRIVATE_DIR="$OBJECT_DIR/private"
DERIVED_DIR="$OBJECT_DIR/derived"
ANALYSIS_DIR="$DERIVED_DIR/analysis"
RAG_DIR="$DERIVED_DIR/rag"

DATA_PATH="${WECHAT_AI_DATA_PATH:-$SOURCE_DIR/data.json}"
TRANSCRIPTS_PATH="${WECHAT_AI_TRANSCRIPTS_PATH:-$SOURCE_DIR/voice_transcriptions.jsonl}"
PROFILE_PATH="${WECHAT_AI_RELATIONSHIP_PROFILE_PATH:-$DERIVED_DIR/relationship_profile.json}"
LEXICON_PATH="${WECHAT_AI_REDACTION_LEXICON_PATH:-$PRIVATE_DIR/redaction_lexicon.json}"
MESSAGES_PATH="$DERIVED_DIR/messages.jsonl"
SESSIONS_PATH="$DERIVED_DIR/sessions.json"
MESSAGES_REDACTED_PATH="$DERIVED_DIR/messages_redacted.jsonl"
SESSIONS_REDACTED_PATH="$DERIVED_DIR/sessions_redacted.json"
REDACTION_MAP_PATH="$PRIVATE_DIR/redaction_map.json"
FAST_ANALYSIS_PATH="$ANALYSIS_DIR/fast_session_results.jsonl"
LOWFREQ_CANDIDATES_PATH="$ANALYSIS_DIR/fast_deep_candidates.json"
LOWFREQ_ANALYSIS_PATH="$ANALYSIS_DIR/lowfreq_results.jsonl"
SUMMARY_PATH="$ANALYSIS_DIR/analysis_summary.json"
MERGED_LOWFREQ_PATH="$ANALYSIS_DIR/merged_lowfreq_events.json"
SEARCH_INDEX_PATH="$RAG_DIR/search_index.json"
VECTOR_INDEX_PATH="$RAG_DIR/vector_index.jsonl"
EMBEDDING_MODEL="${WECHAT_AI_EMBEDDING_MODEL:-hashing}"
FAST_BATCH_SIZE="${FAST_BATCH_SIZE:-20}"
LOWFREQ_BATCH_SIZE="${LOWFREQ_BATCH_SIZE:-5}"
CONTEXT_RADIUS="${CONTEXT_RADIUS:-0}"

if [[ -z "$RELATIONSHIP_TYPE" ]]; then
  RELATIONSHIP_TYPE="$(uv run python - "$OBJECT_DIR/object.json" <<'PY'
import json
import sys
from pathlib import Path

try:
    payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
except Exception:
    payload = {}
print(str(payload.get("relationship_type") or "").strip())
PY
)"
fi

if [[ -z "$RELATIONSHIP_TYPE" ]]; then
  echo "Choose relationship branch first: --relationship-type friends or --relationship-type romantic" >&2
  echo "Object manifests created from the config page already include relationship_type." >&2
  exit 2
fi

if [[ "$RELATIONSHIP_TYPE" != "friends" && "$RELATIONSHIP_TYPE" != "romantic" ]]; then
  echo "relationship profile must be friends or romantic: $RELATIONSHIP_TYPE" >&2
  exit 2
fi
export WECHAT_AI_RELATIONSHIP_PROFILE_PATH="$PROFILE_PATH"
export WECHAT_AI_RELATIONSHIP_TYPE="$RELATIONSHIP_TYPE"
export WECHAT_AI_ACTIVE_OBJECT_ID="$OBJECT_ID"

require_file() {
  local path="$1"
  local label="$2"
  if [[ ! -f "$path" ]]; then
    echo "Missing $label: $path" >&2
    exit 1
  fi
}

run_step() {
  echo
  echo "==> $*"
  "$@"
}

require_file "$DATA_PATH" "WeFlow export"

run_step uv run python -m wechat_relationship_ai.domain.relationship_profile \
  --type "$RELATIONSHIP_TYPE" \
  --output "$PROFILE_PATH"

if [[ ! -f "$LEXICON_PATH" ]]; then
  if [[ "$ALLOW_EMPTY_LEXICON" -eq 1 ]]; then
    mkdir -p "$(dirname "$LEXICON_PATH")"
    printf '{}\n' > "$LEXICON_PATH"
  else
    echo "Missing redaction lexicon: $LEXICON_PATH" >&2
    echo "Create it from examples/redaction_lexicon.example.json, or rerun with --allow-empty-lexicon." >&2
    exit 1
  fi
fi

if [[ "$FRESH" -eq 1 ]]; then
  rm -f \
    "$FAST_ANALYSIS_PATH" \
    "$LOWFREQ_CANDIDATES_PATH" \
    "$LOWFREQ_ANALYSIS_PATH" \
    "$SUMMARY_PATH" \
    "$MERGED_LOWFREQ_PATH" \
    "$SEARCH_INDEX_PATH" \
    "$VECTOR_INDEX_PATH"
  rm -rf \
    "$DERIVED_DIR/checkpoints_fast" \
    "$DERIVED_DIR/llm_raw_fast" \
    "$DERIVED_DIR/llm_raw_lowfreq" \
    "$DERIVED_DIR/llm_raw_lowfreq_merge"
fi

mkdir -p "$DERIVED_DIR" "$PRIVATE_DIR" "$ANALYSIS_DIR" "$RAG_DIR"

run_step uv run python -m wechat_relationship_ai.ingestion.preprocess \
  --data "$DATA_PATH" \
  --transcripts "$TRANSCRIPTS_PATH" \
  --messages-output "$MESSAGES_PATH" \
  --sessions-output "$SESSIONS_PATH"

run_step uv run python -m wechat_relationship_ai.privacy.redact \
  --messages-input "$MESSAGES_PATH" \
  --messages-output "$MESSAGES_REDACTED_PATH" \
  --sessions-input "$SESSIONS_PATH" \
  --sessions-output "$SESSIONS_REDACTED_PATH" \
  --lexicon "$LEXICON_PATH" \
  --mapping "$REDACTION_MAP_PATH"

if [[ "$SKIP_LLM" -eq 1 ]]; then
  echo
  echo "Stopped after redaction. Continue later without --skip-llm."
  exit 0
fi

run_step uv run python -m wechat_relationship_ai.analysis.analyze_sessions \
  --sessions "$SESSIONS_REDACTED_PATH" \
  --output "$FAST_ANALYSIS_PATH" \
  --checkpoint-dir "$DERIVED_DIR/checkpoints_fast" \
  --raw-output-dir "$DERIVED_DIR/llm_raw_fast" \
  --result-profile fast \
  --relationship-profile "$PROFILE_PATH" \
  --batch-size "$FAST_BATCH_SIZE" \
  --max-messages-per-session 30 \
  --max-text-chars-per-message 80 \
  --resume

run_step uv run python -m wechat_relationship_ai.audit.audit_fast_analysis \
  --sessions "$SESSIONS_REDACTED_PATH" \
  --analysis "$FAST_ANALYSIS_PATH" \
  --raw-output-dir "$DERIVED_DIR/llm_raw_fast"

run_step uv run python -m wechat_relationship_ai.analysis.select_fast_deep_candidates \
  --analysis "$FAST_ANALYSIS_PATH" \
  --output "$LOWFREQ_CANDIDATES_PATH"

run_step uv run python -m wechat_relationship_ai.analysis.analyze_lowfreq_candidates \
  --sessions "$SESSIONS_REDACTED_PATH" \
  --candidates "$LOWFREQ_CANDIDATES_PATH" \
  --output "$LOWFREQ_ANALYSIS_PATH" \
  --raw-output-dir "$DERIVED_DIR/llm_raw_lowfreq" \
  --batch-size "$LOWFREQ_BATCH_SIZE" \
  --context-radius "$CONTEXT_RADIUS" \
  --relationship-profile "$PROFILE_PATH" \
  --resume

run_step uv run python -m wechat_relationship_ai.audit.audit_lowfreq_analysis \
  --sessions "$SESSIONS_REDACTED_PATH" \
  --analysis "$LOWFREQ_ANALYSIS_PATH" \
  --raw-output-dir "$DERIVED_DIR/llm_raw_lowfreq"

run_step uv run python -m wechat_relationship_ai.analysis.build_analysis_summary \
  --fast-analysis "$FAST_ANALYSIS_PATH" \
  --lowfreq-analysis "$LOWFREQ_ANALYSIS_PATH" \
  --sessions "$SESSIONS_REDACTED_PATH" \
  --output "$SUMMARY_PATH" \
  --relationship-profile "$PROFILE_PATH"

run_step uv run python -m wechat_relationship_ai.analysis.merge_lowfreq_events \
  --summary "$SUMMARY_PATH" \
  --output "$MERGED_LOWFREQ_PATH" \
  --summary-output "$SUMMARY_PATH" \
  --raw-output-dir "$DERIVED_DIR/llm_raw_lowfreq_merge" \
  --relationship-profile "$PROFILE_PATH" \
  --provider auto

run_step uv run python -m wechat_relationship_ai.rag.search_index \
  --summary "$SUMMARY_PATH" \
  --output "$SEARCH_INDEX_PATH"

run_step uv run python -m wechat_relationship_ai.rag.vector_rag build \
  --model "$EMBEDDING_MODEL" \
  --sessions "$SESSIONS_REDACTED_PATH" \
  --messages "$MESSAGES_REDACTED_PATH" \
  --summary "$SUMMARY_PATH" \
  --output "$VECTOR_INDEX_PATH"

run_step npm run frontend:build

echo
echo "MVP artifacts are ready."
echo "Object:"
echo "  $OBJECT_ID"
echo "Dashboard:"
echo "  uv run uvicorn wechat_relationship_ai.api:app --host 0.0.0.0 --port 8000"
echo "Important outputs:"
echo "  $PROFILE_PATH"
echo "  $SUMMARY_PATH"
echo "  $SEARCH_INDEX_PATH"
echo "  $VECTOR_INDEX_PATH"

if [[ "$SERVE" -eq 1 ]]; then
  exec uv run uvicorn wechat_relationship_ai.api:app --host 0.0.0.0 --port 8000
fi
