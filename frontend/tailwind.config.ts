import typography from "@tailwindcss/typography";
import type { Config } from "tailwindcss";
import plugin from "tailwindcss/plugin";

/**
 * `pane-md:` and `pane-lg:` lay a page out by the width of the pane it is in, not the
 * window's: the app shell makes each page's pane a size container, and in the split view a
 * page gets only part of the window (docs/components/web-app.md WA-2).
 */
const paneWidths = plugin((api) => {
  api.addVariant("pane-md", "@container (min-width: 640px)");
  api.addVariant("pane-lg", "@container (min-width: 960px)");
});

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: { extend: {} },
  plugins: [typography, paneWidths],
} satisfies Config;
