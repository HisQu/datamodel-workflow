// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { addReportImage, reportIssue } from "../../api/issueReportsApi";
import { UiErrorException } from "../../errors/uiError";
import i18n from "../../i18n";
import IssueReportPage from "./IssueReportPage";

/**
 * A problem report's pictures (F13): pasted or dropped, sent after the report, so the
 * report is whole whatever happens to a picture; a picture that failed is named and sent
 * again, alone. Fictional data only.
 */

vi.mock("../../api/issueReportsApi", () => ({ reportIssue: vi.fn(), addReportImage: vi.fn() }));
vi.mock("../../shell/workspace", () => ({ usePaneQuery: () => [new URLSearchParams(), vi.fn()] }));
// happy-dom draws no canvas: a readable picture comes back as itself, anything else is refused.
vi.mock("../../shared/images/pictures", () => ({
  fittedPicture: (file: File) =>
    file.type.startsWith("image/") ? Promise.resolve(file) : Promise.reject(new Error("unreadable")),
}));

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  Object.assign(URL, { createObjectURL: (picture: File) => `blob:${picture.name}`, revokeObjectURL: vi.fn() });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  vi.mocked(reportIssue).mockReset().mockResolvedValue("fictional-issue");
  vi.mocked(addReportImage).mockReset().mockResolvedValue(undefined);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
});

const picture = (name: string, type = "image/png") => new File(["fictional bytes"], name, { type });
const settle = () =>
  act(async () => {
    for (let turn = 0; turn < 40; turn += 1) await Promise.resolve();
  });

async function write(title: string, body: string) {
  await act(async () => {
    root.render(createElement(IssueReportPage));
    await Promise.resolve();
  });
  const [titleInput, bodyInput] = [container.querySelector("input[type=text]"), container.querySelector("textarea")];
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(titleInput, title);
    titleInput?.dispatchEvent(new Event("input", { bubbles: true }));
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(bodyInput, body);
    bodyInput?.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}

/** Each list is one paste; several are pasted before any is prepared. */
async function paste(...pastes: File[][]) {
  await act(async () => {
    for (const files of pastes) {
      container
        .querySelector("textarea")
        ?.dispatchEvent(
          Object.assign(new Event("paste", { bubbles: true, cancelable: true }), { clipboardData: { files } }),
        );
    }
    await Promise.resolve();
  });
  await settle();
}

/** The pictures' drop area, found by the name it gives assistive technology. */
function dropArea() {
  const area = [...container.querySelectorAll<HTMLElement>('[role="group"]')].find(
    (element) =>
      document.getElementById(element.getAttribute("aria-labelledby") ?? "")?.textContent === "Drop files here",
  );
  if (area === undefined) throw new Error("no drop area named 'Drop files here'");
  return area;
}

async function drop(files: File[]) {
  await act(async () => {
    dropArea().dispatchEvent(
      Object.assign(new Event("drop", { bubbles: true, cancelable: true }), { dataTransfer: { files } }),
    );
    await Promise.resolve();
  });
  await settle();
}

const button = (name: string) =>
  [...container.querySelectorAll("button")].find(
    (element) => element.textContent === name || element.getAttribute("aria-label") === name,
  );
const click = async (name: string) => {
  await act(async () => {
    button(name)?.click();
    await Promise.resolve();
  });
  await settle();
};

it("sends the report first, then each picture; a picture that failed is named and sent again alone", async () => {
  await write("Saving froze", "It froze.");
  const [first, second] = [picture("first.png"), picture("second.png")];
  await paste([first, second]);
  expect(button("Picture 1")).toBeDefined();
  expect(button("Picture 2")).toBeDefined();
  vi.mocked(addReportImage)
    .mockResolvedValueOnce(undefined)
    .mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }));

  await click("Send report");
  expect(reportIssue).toHaveBeenCalledExactlyOnceWith({ title: "Saving froze", body: "It froze." });
  expect(vi.mocked(addReportImage).mock.calls).toEqual([
    ["fictional-issue", first],
    ["fictional-issue", second],
  ]);
  expect(container.textContent).toContain("Thank you. Your report was sent.");
  expect(container.textContent).toContain("Picture 2 wasn't added to your report.");

  vi.mocked(addReportImage).mockClear();
  await click("Try again");
  expect(reportIssue).toHaveBeenCalledOnce();
  expect(vi.mocked(addReportImage).mock.calls).toEqual([["fictional-issue", second]]);
  expect(container.textContent).toContain("Thank you. Your report was sent.");
  expect(container.querySelector('[role="alert"]')).toBeNull();
});

it("takes pictures by drop or by a paste on the focused drop area, and opens no file dialog (#225)", async () => {
  await write("Saving froze", "It froze.");
  expect(container.querySelector("input[type=file]")).toBeNull();
  await drop([picture("dropped.png")]);
  expect(button("Picture 1")).toBeDefined();

  // Keyboard only: the area is reached with Tab, says a paste works, and a paste there adds the picture.
  const area = dropArea();
  expect(area.tabIndex).toBe(0);
  const description = (area.getAttribute("aria-describedby") ?? "")
    .split(" ")
    .map((id) => document.getElementById(id)?.textContent)
    .join(" ");
  expect(description).toContain("You can also paste them.");
  area.focus();
  expect(document.activeElement).toBe(area);
  await act(async () => {
    area.dispatchEvent(
      Object.assign(new Event("paste", { bubbles: true, cancelable: true }), {
        clipboardData: { files: [picture("pasted.png")] },
      }),
    );
    await Promise.resolve();
  });
  await settle();
  expect(button("Picture 2")).toBeDefined();

  await click("Send report");
  expect(reportIssue).toHaveBeenCalledOnce();
  expect(addReportImage).toHaveBeenCalledTimes(2);
});

it("takes no picture while the report is being sent, so none is left out unseen", async () => {
  await write("Saving froze", "It froze.");
  let reported: (id: string) => void = () => undefined;
  vi.mocked(reportIssue).mockReturnValueOnce(
    new Promise((resolve) => {
      reported = resolve;
    }),
  );
  await click("Send report");
  // A paste can still reach the form through selected text in some browsers.
  await paste([picture("late.png")]);
  // The send took its list at the click: a picture listed now would show and never be sent.
  expect(button("Picture 1")).toBeUndefined();
  await act(async () => {
    reported("fictional-issue");
    await Promise.resolve();
  });
  await settle();
  expect(container.textContent).toContain("Thank you. Your report was sent.");
  expect(addReportImage).not.toHaveBeenCalled();
});

it("refuses in place what can't be read and what is past the limit", async () => {
  await write("Saving froze", "It froze.");
  // A file that can't be read leaves its place to the next one.
  await paste([picture("notes.txt", "text/plain"), ...["1", "2", "3", "4", "5"].map((name) => picture(`${name}.png`))]);
  expect(button("Picture 5")).toBeDefined();
  expect(container.textContent).toContain("notes.txt wasn't added: it can't be read as a picture.");
  // A full report's drop area takes no focus, so nothing is pasted into it.
  expect(dropArea().getAttribute("aria-disabled")).toBe("true");
  expect(dropArea().hasAttribute("tabindex")).toBe(false);

  await click("Remove Picture 1");
  expect(button("Picture 5")).toBeUndefined();
  // Two pastes at once count against one limit.
  await paste([picture("a.png"), picture("b.png")], [picture("c.png")]);
  expect(button("Picture 5")).toBeDefined();
  expect(button("Picture 6")).toBeUndefined();
  expect(container.textContent).toMatch(/[bc]\.png wasn't added: a report has at most 5 pictures\./);

  await click("Send report");
  expect(addReportImage).toHaveBeenCalledTimes(5);
});
