import { useEffect, useState } from "react";
import { Link } from "react-router";
import { getItemVersion } from "../../api/content/itemsApi";
import { appPaths } from "../../app/appPaths";
import { shortVersion } from "./itemReferences";

/**
 * A pinned item version as people read it: the item's name and its short version
 * (authoring-ui.md AU-8: "pinned references shown by item name and short version"),
 * linking to the item page. Names are read once per reference and kept for the session;
 * one that cannot be read shows the reference itself.
 */

const names = new Map<string, Promise<string | null>>();

function nameOf(reference: string): Promise<string | null> {
  let pending = names.get(reference);
  if (pending === undefined) {
    pending = getItemVersion(reference).then(
      (item) => item.name,
      () => null,
    );
    names.set(reference, pending);
  }
  return pending;
}

export default function ItemReferenceName({ reference, link = true }: { reference: string; link?: boolean }) {
  const [name, setName] = useState<string | null>(null);
  useEffect(() => {
    let current = true;
    void nameOf(reference).then((found) => {
      if (current) {
        setName(found);
      }
    });
    return () => {
      current = false;
    };
  }, [reference]);
  const text = (
    <>
      {name ?? <span className="font-mono">{reference.split("@")[0]?.slice(0, 8)}…</span>}
      <span className="app-text-muted font-mono"> @{shortVersion(reference)}</span>
    </>
  );
  return link ? (
    <Link to={appPaths.item(reference)} className="app-link underline" title={reference}>
      {text}
    </Link>
  ) : (
    <span title={reference}>{text}</span>
  );
}
