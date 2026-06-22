import { describe, expect, it } from "vitest";

import { isComposingInput } from "../keyboard";

function keyboardEvent(fields: Partial<KeyboardEvent>): KeyboardEvent {
  return fields as KeyboardEvent;
}

describe("isComposingInput", () => {
  it("detects IME composition enter events", () => {
    const event = keyboardEvent({
      key: "Enter",
      isComposing: true
    });

    expect(isComposingInput(event)).toBe(true);
  });

  it("detects legacy IME process key events", () => {
    const event = keyboardEvent({
      key: "Process"
    });

    expect(isComposingInput(event)).toBe(true);
  });

  it("allows normal enter events", () => {
    const event = keyboardEvent({
      key: "Enter"
    });

    expect(isComposingInput(event)).toBe(false);
  });
});
