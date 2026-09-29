export type DownloadFormat = "txt" | "md" | "json";

const MIME_BY_FORMAT: Record<DownloadFormat, string> = {
  txt: "text/plain;charset=utf-8",
  md: "text/markdown;charset=utf-8",
  json: "application/json;charset=utf-8",
};

const DEFAULT_BASENAME = "export";

export function sanitizeDownloadBaseName(value: string): string {
  return value
    .trim()
    .replace(/[^a-zA-Z0-9-_.]+/g, "-")
    .replace(/-{2,}/g, "-")
    .replace(/^-+|-+$/g, "") || DEFAULT_BASENAME;
}

function formatTimestamp(date: Date): string {
  return date.toISOString().replace(/[:.]/g, "-");
}

export function formatDownloadFilename(
  baseName: string,
  format: DownloadFormat,
  options?: { includeTimestamp?: boolean; timestamp?: Date }
): string {
  const safeBase = sanitizeDownloadBaseName(baseName || DEFAULT_BASENAME);
  const includeTimestamp = options?.includeTimestamp ?? true;
  const timestamp = includeTimestamp ? `_${formatTimestamp(options?.timestamp || new Date())}` : "";
  return `${safeBase}${timestamp}.${format}`;
}

export function getMimeType(format: DownloadFormat): string {
  return MIME_BY_FORMAT[format];
}

export function downloadFile(params: { filename: string; content: string | Blob; format?: DownloadFormat }): void {
  const mimeType = params.format ? MIME_BY_FORMAT[params.format] : undefined;
  const blob =
    params.content instanceof Blob
      ? params.content
      : new Blob([params.content], { type: mimeType || MIME_BY_FORMAT.txt });

  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = params.filename;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
}

export function formatBodyForDownload(data: unknown, format: DownloadFormat): string {
  if (format === "json") {
    return JSON.stringify(data, null, 2);
  }
  if (typeof data === "string") {
    return data;
  }
  if (Array.isArray(data)) {
    return data.join("\n");
  }
  return String(data ?? "");
}
