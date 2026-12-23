// @vitest-environment happy-dom
import { describe, expect, it } from "vitest";
import { editorNode } from "../../../ui/content/source/monaco/editorInput.test.fixture";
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
    // leaves modified keys alone.
    expect(reviewKeyAction(press("j", { ctrlKey: true }))).toBeNull();
  });

  // Spec: curation-ui.md CU-8: "Keys never fire inside text fields"; Escape closes what is open there too (#356).
  it("leaves every key typed into the source editor to it, but Escape", () => {
    const target = editorNode("div").textbox;
    const acting = ["j", "k", "n", "N", "o", "x", "c", "t", "/", "[", "]", "a", "r", "m", "?"].filter(
      (key) => reviewKeyAction(press(key, { target })) !== null,
    );
    expect(acting).toEqual([]);
    expect(reviewKeyAction(press("Escape", { target }))).toBe("close");
  });
});
