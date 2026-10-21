import { describe, expect, it } from "vitest";
import { reviewKeyAction } from "./keyboard";

const press = (key: string, extra: Partial<{ ctrlKey: boolean; target: EventTarget | null }> = {}) => ({
  key,
  ctrlKey: extra.ctrlKey ?? false,
  metaKey: false,
  altKey: false,
  target: extra.target ?? null,
});

describe("reviewKeyAction", () => {
  it("maps the review keys", () => {
    expect(reviewKeyAction(press("j"))).toBe("nextUnit");
    expect(reviewKeyAction(press("ArrowUp"))).toBe("previousUnit");
    expect(reviewKeyAction(press("n"))).toBe("nextUnresolved");
    expect(reviewKeyAction(press("N"))).toBe("previousUnresolved");
    expect(reviewKeyAction(press("o"))).toBe("markOk");
    expect(reviewKeyAction(press("m"))).toBe("merge");
    expect(reviewKeyAction(press("["))).toBe("toggleOutline");
    expect(reviewKeyAction(press("]"))).toBe("toggleContext");
    expect(reviewKeyAction(press("q"))).toBeNull();
  });

  it("leaves modified keys alone", () => {
    expect(reviewKeyAction(press("j", { ctrlKey: true }))).toBeNull();
  });
});
