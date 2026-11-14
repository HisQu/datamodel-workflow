/** A file name from a title (`"Fictional: houses!"` → `fictional-houses.md`), `fallback` where nothing of it is left. */
export function textFileName(title: string, fallback: string, extension: string): string {
  const stem = title
    .toLowerCase()
    .replace(/[^a-z0-9äöüß]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return `${stem === "" ? fallback : stem.slice(0, 60)}.${extension}`;
}

/** Saves `text` as a file the browser downloads, of media type `type`. */
export function downloadText(fileName: string, text: string, type: string): void {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(url);
}
