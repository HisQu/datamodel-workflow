import React from "react";
import { classNames } from "../ui/classNames";

interface Props {
  src: string | null;
  username: string;
  alt?: string;
  large?: boolean;
}

export default function AccountPortrait({ src, username, alt = "", large = false }: Props) {
  return <span className={classNames("inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full border font-semibold",
    large ? "h-16 w-16 text-xl" : "h-7 w-7 text-xs")}
    style={{ borderColor: "var(--app-border)", background: "var(--app-surface-muted)" }}>
    {src ? <img src={src} alt={alt} className="h-full w-full object-cover" /> :
      <span aria-hidden="true">{username.slice(0, 1).toUpperCase() || "?"}</span>}
  </span>;
}
