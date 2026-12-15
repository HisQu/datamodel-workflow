import { describe, expect, it } from "vitest";
import { formatBytes } from "./numbers";

// Spec: accounts.md SU-1: an administrator reads the free-disk floor as it was set; a floor of
// 2 GiB must not read as "2.1GB" and make the setting look wrong.
describe("formatBytes", () => {
  it("writes a size in binary units, as the server's settings are set", () => {
    expect(formatBytes(2_147_483_648, "en")).toBe("2\u00a0GiB");
    expect(formatBytes(4_294_967_296, "de")).toBe("4\u00a0GiB");
  });

  it("keeps one decimal in the reader's language and a space before the unit", () => {
    expect(formatBytes(1.5 * 2 ** 30, "en")).toBe("1.5\u00a0GiB");
    expect(formatBytes(1.5 * 2 ** 30, "de")).toBe("1,5\u00a0GiB");
    expect(formatBytes(512, "en")).toBe("512\u00a0B");
  });
});
