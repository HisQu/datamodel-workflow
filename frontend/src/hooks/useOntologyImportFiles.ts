import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { OntologyManifestFile } from "./useOntologyFileManifest";

export interface OntologyImportFileSelection {
  id: string;
  filename: string;
  ttlContent: string;
  known: boolean;
  label?: string;
}

export function useOntologyImportFiles(manifestFiles: OntologyManifestFile[]) {
  const [files, setFiles] = useState<OntologyImportFileSelection[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [reading, setReading] = useState(false);
  const readers = useRef(new Set<FileReader>());
  const epoch = useRef(0);
  const manifestByFilename = useMemo(
    () => new Map(manifestFiles.map((file) => [file.filename, file])),
    [manifestFiles]
  );
  const payload = useMemo(
    () => files.filter((file) => file.known).map((file) => ({
      id: file.id, ttl_content: file.ttlContent,
    })),
    [files]
  );
  const selectedIds = new Set(payload.map((file) => file.id));
  const complete = !reading && manifestFiles.length > 0 && files.length > 0 &&
    files.every((file) => file.known && file.ttlContent.trim()) &&
    manifestFiles.every((file) => selectedIds.has(file.id));

  const cancelReads = useCallback(() => {
    epoch.current += 1;
    readers.current.forEach((reader) => reader.abort());
    readers.current.clear();
  }, []);
  useEffect(() => cancelReads, [cancelReads]);

  const reset = useCallback(() => {
    cancelReads();
    setFiles([]);
    setError(null);
    setReading(false);
  }, [cancelReads]);
  const remove = useCallback((id: string) => {
    setFiles((previous) => previous.filter((file) => file.id !== id));
  }, []);
  const read = useCallback(async (fileList: FileList | File[]) => {
    const readEpoch = epoch.current;
    setError(null);
    const ttlFiles = Array.from(fileList).filter((file) => file.name.endsWith(".ttl"));
    if (!ttlFiles.length) return;
    setReading(true);
    try {
      const selections = await Promise.all(
        ttlFiles.map((file) =>
          new Promise<OntologyImportFileSelection>((resolve, reject) => {
            const manifestFile = manifestByFilename.get(file.name);
            const reader = new FileReader();
            readers.current.add(reader);
            reader.onloadend = () => {
              readers.current.delete(reader);
              if (readEpoch === epoch.current) setReading(readers.current.size > 0);
            };
            const fail = () => reject(new Error(
              `Could not read ${file.name}. Select the file again to retry.`
            ));
            reader.onerror = fail;
            reader.onabort = fail;
            reader.onload = () => resolve({
              id: manifestFile?.id || `unknown:${file.name}`,
              filename: file.name,
              ttlContent: String(reader.result || ""),
              known: Boolean(manifestFile),
              label: manifestFile?.label,
            });
            try {
              reader.readAsText(file);
            } catch {
              readers.current.delete(reader);
              setReading(readers.current.size > 0);
              fail();
            }
          })
        )
      );
      if (readEpoch !== epoch.current) return;
      setFiles((previous) => {
        const byId = new Map(previous.map((file) => [file.id, file]));
        selections.forEach((file) => byId.set(file.id, file));
        return Array.from(byId.values());
      });
    } catch (readError) {
      if (readEpoch === epoch.current) {
        setError(readError instanceof Error ? readError.message : "Could not read ontology files.");
      }
    }
  }, [manifestByFilename]);

  return { files, payload, complete, error, read, remove, reset };
}
