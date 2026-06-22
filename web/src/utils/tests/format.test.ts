import { describe, expect, it } from "vitest";

import { escapeHtml, formatDateRange, formatScore, metricLabel } from "../format";

describe("format utils", () => {
  it("escapes HTML text", () => {
    expect(escapeHtml(`<script>"x"</script>`)).toBe("&lt;script&gt;&quot;x&quot;&lt;/script&gt;");
  });

  it("formats scores and metric labels", () => {
    expect(formatScore(82.4)).toBe("82");
    expect(formatScore(undefined)).toBe("--");
    expect(metricLabel("coldness_score")).toBe("冷淡度");
  });

  it("formats date ranges without throwing on empty values", () => {
    expect(formatDateRange(undefined, undefined)).toBe("-- ~ --");
  });
});
