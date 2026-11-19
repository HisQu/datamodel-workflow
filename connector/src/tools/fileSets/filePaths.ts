import { FileSetStagingRefused } from "./fileSetReader.js";

/**
 * The paths of one file set, checked before anything is written (design attacks A-3, A-20):
 * each is plain segments joined by `/` that stays inside its input folder on this PC's file
 * system, and no two paths, or a path and another's folder, name the same place.
 */
const maximumPathBytes = 1024;
const maximumSegments = 32;
const maximumSegmentBytes = 255;
const forbiddenAnywhere = /[\\:\p{Cc}]/u;
/** Names Windows refuses or reroutes, with or without an extension, and its reserved characters. */
const windowsDevice = /^(?:CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³]|CONIN\$|CONOUT\$)(?:\.|$)/i;
const windowsForbidden = /[<>"|?*]/;

export class FileSetPaths {
  /** Every file and folder seen so far, by the key this file system compares names with. */
  private readonly files = new Set<string>();
  private readonly folders = new Set<string>();

  constructor(private readonly windows: boolean = process.platform === "win32") {}

  /**
   * Accepts `path` or throws: never two places that are one on this file system. Returns how
   * many folders it adds, for the staging budget.
   */
  add(path: string): number {
    if (!plainFileSetPath(path, this.windows)) throw new FileSetStagingRefused("A file set path is not a plain relative path.");
    const key = this.windows ? path.toLowerCase() : path;
    if (this.files.has(key) || this.folders.has(key)) throw new FileSetStagingRefused("A file set names one place twice.");
    const segments = key.split("/");
    let added = 0;
    for (let end = 1; end < segments.length; end += 1) {
      const folder = segments.slice(0, end).join("/");
      if (this.files.has(folder)) throw new FileSetStagingRefused("A file set names a file where another needs a folder.");
      if (!this.folders.has(folder)) {
        this.folders.add(folder);
        added += 1;
      }
    }
    this.files.add(key);
    return added;
  }
}

/** Whether `path` is 1 to 32 plain segments that stay inside their folder. */
export function plainFileSetPath(path: string, windows: boolean): boolean {
  if (path === "" || Buffer.byteLength(path, "utf8") > maximumPathBytes) return false;
  const segments = path.split("/");
  if (segments.length > maximumSegments) return false;
  return segments.every((segment) =>
    segment !== "" &&
    segment !== "." &&
    segment !== ".." &&
    Buffer.byteLength(segment, "utf8") <= maximumSegmentBytes &&
    !forbiddenAnywhere.test(segment) &&
    (!windows || (!windowsDevice.test(segment) && !windowsForbidden.test(segment) && !/[. ]$/.test(segment))),
  );
}
