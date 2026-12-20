import { describe, expect, it, vi } from "vitest";
import { ItemNameCache } from "./itemNameCache";

describe("session and project item names", () => {
  it("shares a successful lookup only within its session and project", async () => {
    const load = vi.fn().mockResolvedValue("Fictional item");
    const first = new ItemNameCache("fictional-session-a", "project-a", load);
    await expect(first.nameOf("item@version")).resolves.toBe("Fictional item");
    await first.nameOf("item@version");
    expect(load).toHaveBeenCalledTimes(1);

    const otherProject = new ItemNameCache("fictional-session-a", "project-b", load);
    await otherProject.nameOf("item@version");
    first.clear();
    const otherSession = new ItemNameCache("fictional-session-b", "project-a", load);
    await otherSession.nameOf("item@version");
    expect(load).toHaveBeenCalledTimes(3);
  });

  it("does not look up names when signed out or without a project", async () => {
    const load = vi.fn();
    await expect(new ItemNameCache(null, "project-a", load).nameOf("item@version")).resolves.toBeNull();
    await expect(new ItemNameCache("session-a", null, load).nameOf("item@version")).resolves.toBeNull();
    expect(load).not.toHaveBeenCalled();
  });

  it("retries a denied or transient lookup instead of caching the failure", async () => {
    const load = vi.fn().mockRejectedValueOnce(new Error("Fictional failure")).mockResolvedValue("Recovered name");
    const cache = new ItemNameCache("session-a", "project-a", load);
    await expect(cache.nameOf("item@version")).resolves.toBeNull();
    await expect(cache.nameOf("item@version")).resolves.toBe("Recovered name");
    expect(load).toHaveBeenCalledTimes(2);
  });

  it("clears cached names and discards pending results on scope disposal", async () => {
    let finish: (name: string) => void = () => {
      throw new Error("Lookup has not started");
    };
    const load = vi.fn(
      () =>
        new Promise<string>((resolve) => {
          finish = resolve;
        }),
    );
    const cache = new ItemNameCache("session-a", "project-a", load);
    const pending = cache.nameOf("item@version");
    void cache.nameOf("item@version");
    expect(load).toHaveBeenCalledTimes(1); // the second lookup shares the running one
    cache.clear();
    finish("Previous session's name");
    await expect(pending).resolves.toBeNull();
    const refreshed = cache.nameOf("item@version");
    finish("Current name");
    await expect(refreshed).resolves.toBe("Current name");
    expect(load).toHaveBeenCalledTimes(2);
  });

  it("bounds retained lookups", async () => {
    const load = vi.fn().mockResolvedValue("Fictional item");
    const cache = new ItemNameCache("session-a", "project-a", load);
    for (let index = 0; index < 257; index += 1) {
      await cache.nameOf(`item-${index}@version`);
    }
    await cache.nameOf("item-0@version");
    expect(load).toHaveBeenCalledTimes(258);
  });
});
