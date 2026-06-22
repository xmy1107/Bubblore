export function escapeHtml(value: unknown): string {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function formatScore(value: unknown): string {
  const numberValue = Number(value);
  if (!Number.isFinite(numberValue)) {
    return "--";
  }
  return numberValue.toFixed(0);
}

export function formatDateTime(value: unknown): string {
  if (!value) {
    return "--";
  }
  const date = new Date(String(value));
  if (Number.isNaN(date.getTime())) {
    return String(value);
  }
  return date.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false
  });
}

export function formatDateRange(start: unknown, end: unknown): string {
  return `${formatDateTime(start)} ~ ${formatDateTime(end)}`;
}

export function metricLabel(key: string): string {
  const labels: Record<string, string> = {
    session_id: "默认顺序",
    time: "时间",
    coldness_score: "冷淡度",
    sweetness_score: "亲密度",
    care_score: "关心度",
    user_a_emotion_score: "用户 A 情绪",
    user_b_emotion_score: "用户 B 情绪"
  };
  return labels[key] ?? key;
}
