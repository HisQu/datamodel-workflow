import { describe, expect, it, vi } from "vitest";

import { TrayChannel } from "../../src/cli/trayChannel.js";

describe("the tray channel", () => {
  it("tells the tray that the owner chose Update, in the one line the tray reads for it (F159)", () => {
    const written: string[] = [];
    const write = vi.spyOn(process.stdout, "write").mockImplementation((chunk) => {
      written.push(String(chunk));
      return true;
    });
    const channel = new TrayChannel(() => undefined);
    try {
      channel.installUpdate();
    } finally {
      channel.close();
      write.mockRestore();
    }
    // connector/packaging/tray/src-tauri/src/status.rs parses exactly this line.
    expect(written).toEqual(['{"kind":"install_update"}\n']);
  });
});
