export function parseRegestIdsInput(rawInput: string): string[] {
  const ids: string[] = [];
  const seen = new Set<string>();

  const lines = rawInput.split(/\r?\n/);
  lines.forEach((rawLine, index) => {
    const lineNo = index + 1;
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) {
      return;
    }

    if (line.includes("-")) {
      const parts = line.split("-", 2).map((part) => part.trim());
      const startRaw = parts[0];
      const endRaw = parts[1];
      if (!/^\d+$/.test(startRaw) || !/^\d+$/.test(endRaw)) {
        throw new Error(
          `Ungueltige Range in Zeile ${lineNo}: '${line}'. Erwartet: 10300077-10300078.`
        );
      }

      const startValue = Number.parseInt(startRaw, 10);
      const endValue = Number.parseInt(endRaw, 10);
      if (endValue < startValue) {
        throw new Error(`Range-Ende vor Start in Zeile ${lineNo}: '${line}'.`);
      }

      const width = Math.max(startRaw.length, endRaw.length);
      for (let value = startValue; value <= endValue; value += 1) {
        const regestId = String(value).padStart(width, "0");
        if (!seen.has(regestId)) {
          seen.add(regestId);
          ids.push(regestId);
        }
      }
      return;
    }

    if (!/^\d+$/.test(line)) {
      throw new Error(
        `Ungueltige Regest-ID in Zeile ${lineNo}: '${line}'. Nur Zahlen oder Ranges sind erlaubt.`
      );
    }

    if (!seen.has(line)) {
      seen.add(line);
      ids.push(line);
    }
  });

  return ids;
}
