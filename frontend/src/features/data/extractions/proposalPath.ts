import { appPaths } from "../../../app/appPaths";

export function proposalPath(source: string) {
  const [thread = "", entry = ""] = source.split("#");
  return appPaths.extraction(thread, Number(entry));
}
