import { expect, it } from "vitest";
import { originInputText, passagesInputText, readPassagesInput } from "./passageInput";

it("reads back the passages it wrote for the keep step, as KeepMemoryBody.sources (ADR-0031 D5)", () => {
  const text = passagesInputText([{ entry: "thread-1#4", quote: "a fictional passage", occurrence: 2 }]);
  expect(readPassagesInput(text)).toEqual([{ entry: "thread-1#4", quote: "a fictional passage", occurrence: 2 }]);
  expect(originInputText("thread-1")).toBe("thread-1");
  expect(originInputText("thread-1", "annotate")).toBe("thread-1/annotate");
});

it("refuses an input the server would not take, rather than keeping part of it", () => {
  expect(readPassagesInput("not json")).toBeNull();
  expect(readPassagesInput("[]")).toBeNull();
  expect(readPassagesInput(JSON.stringify([{ entry: "thread-1#4", quote: "", occurrence: 1 }]))).toBeNull();
  expect(
    readPassagesInput(JSON.stringify([{ entry: "thread-1#4", quote: "a", occurrence: 1 }, { entry: 5 }])),
  ).toBeNull();
});
