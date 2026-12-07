import { describe, expect, it } from "vitest";
import { paletteDrop, writePaletteDrag, type PaletteItem } from "./paletteDrag";

/** A drag's data, as much of `DataTransfer` as the palette uses. */
function transfer(): DataTransfer {
  const data = new Map<string, string>();
  return {
    effectAllowed: "none",
    getData: (type: string) => data.get(type) ?? "",
    setData: (type: string, value: string) => {
      data.set(type, value);
    },
  } as unknown as DataTransfer;
}

describe("paletteDrop", () => {
  const item: PaletteItem = { kind: "step", reference: `fictional-step@${"a".repeat(40)}`, name: "Find people" };

  it("adds a palette item as an input step above the pipeline and as a pipeline step on it", () => {
    const dragged = transfer();
    writePaletteDrag(dragged, item);
    expect(paletteDrop(dragged, "above_pipeline")).toEqual({ item, role: "input" });
    expect(paletteDrop(dragged, "pipeline")).toEqual({ item, role: "main" });
    // takes nothing else dropped on the canvas.
    {
      const other = transfer();
      other.setData("text/plain", "fictional text");
      expect(paletteDrop(other, "pipeline")).toBeNull();
    }
  });
});
