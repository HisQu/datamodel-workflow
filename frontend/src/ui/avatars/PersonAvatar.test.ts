// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { rememberAvatarVersion } from "./avatarVersions";
import PersonAvatar from "./PersonAvatar";

const readAvatarVersion = vi.hoisted(() => vi.fn<(userId: string) => Promise<string | null>>());
vi.mock("../../api/avatarsApi", () => ({
  readAvatarVersion,
  avatarPictureUrl: (userId: string, version: string) =>
    `/api/accounts/users/${userId}/avatar/picture?version=${version}`,
}));

let host: HTMLDivElement;
let root: Root;

beforeEach(() => {
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  readAvatarVersion.mockReset();
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
});

async function show(...people: readonly { userId: string | null; name: string }[]): Promise<void> {
  await act(async () => {
    root.render(people.map((person, index) => createElement(PersonAvatar, { key: index, ...person })));
    await Promise.resolve();
  });
}

describe("a person's avatar", () => {
  it("shows the generated avatar, and the picture over it once it has loaded", async () => {
    readAvatarVersion.mockResolvedValue("v1");
    await show({ userId: "ada-1", name: "Ada Curator" }, { userId: "ada-1", name: "Ada Renamed" });
    expect(readAvatarVersion).toHaveBeenCalledTimes(1);
    const [first, second] = host.querySelectorAll(".app-avatar");
    // Drawn from the account ID, so a new name keeps the same avatar.
    expect(first?.querySelector("svg")?.outerHTML).toBe(second?.querySelector("svg")?.outerHTML);
    const picture = first?.querySelector("img");
    expect(picture?.getAttribute("src")).toContain("version=v1");
    expect(picture?.classList.contains("app-avatar-picture-loaded")).toBe(false);
    act(() => {
      picture?.dispatchEvent(new Event("load"));
    });
    expect(picture?.classList.contains("app-avatar-picture-loaded")).toBe(true);
  });

  it("stays generated without a picture or an ID, and follows the person's own change", async () => {
    readAvatarVersion.mockResolvedValue(null);
    await show({ userId: "bo-2", name: "Bo" }, { userId: null, name: "Cy Reader" });
    expect(host.querySelectorAll("img")).toHaveLength(0);
    expect(host.querySelectorAll(".app-avatar > svg")).toHaveLength(2);
    act(() => {
      rememberAvatarVersion("bo-2", "v2");
    });
    expect(host.querySelector("img")?.getAttribute("src")).toContain("version=v2");
    act(() => {
      rememberAvatarVersion("bo-2", null);
    });
    expect(host.querySelectorAll("img")).toHaveLength(0);
  });

  it.each(["answers none", "fails"])(
    "keeps a picture saved while an earlier read that %s was on its way",
    async (outcome) => {
      let finish: (version: string | null) => void = () => undefined;
      let fail: (error: Error) => void = () => undefined;
      readAvatarVersion.mockReturnValueOnce(
        new Promise((resolve, reject) => {
          finish = resolve;
          fail = reject;
        }),
      );
      const userId = `cy-${outcome}`;
      await show({ userId, name: "Cy Reader" });
      act(() => {
        rememberAvatarVersion(userId, "saved");
      });
      await act(async () => {
        if (outcome === "fails") fail(new Error("offline"));
        else finish(null);
        await Promise.resolve();
      });
      expect(host.querySelector("img")?.getAttribute("src")).toContain("version=saved");
    },
  );
});
