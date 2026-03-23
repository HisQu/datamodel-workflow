import { normalizeRegestIdInput } from "./regestIdFormatter";

function parseSingleIdOrThrow(raw: string, lineNo: number, line: string): string {
  const normalized = normalizeRegestIdInput(raw);
  if (!normalized) {
    throw new Error(
      `Ungueltige Regest-ID in Zeile ${lineNo}: '${line}'. Nur Zahlen oder Ranges sind erlaubt.`
    );
  }
  return normalized;
}

function parseRangeBoundaryOrThrow(raw: string, lineNo: number, line: string): string {
  const normalized = normalizeRegestIdInput(raw);
  if (!normalized) {
    throw new Error(
      `Ungueltige Range in Zeile ${lineNo}: '${line}'. Erwartet: 10300077-10300078.`
    );
  }
  return normalized;
}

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
      const startId = parseRangeBoundaryOrThrow(parts[0], lineNo, line);
      const endId = parseRangeBoundaryOrThrow(parts[1], lineNo, line);

      const startValue = Number.parseInt(startId, 10);
      const endValue = Number.parseInt(endId, 10);
      if (endValue < startValue) {
        throw new Error(`Range-Ende vor Start in Zeile ${lineNo}: '${line}'.`);
      }

      for (let value = startValue; value <= endValue; value += 1) {
        const regestId = String(value).padStart(8, "0");
        if (!seen.has(regestId)) {
          seen.add(regestId);
          ids.push(regestId);
        }
      }
      return;
    }

    const normalized = parseSingleIdOrThrow(line, lineNo, line);
    if (!seen.has(normalized)) {
      seen.add(normalized);
      ids.push(normalized);
    }
  });

  return ids;
}