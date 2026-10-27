import { classNames } from "../styles/classNames";
import { initials } from "./initials";

/**
 * A person's avatar: the initials of their name in a circle (F14). The generated wave
 * avatar and uploaded pictures wait for Johannes's decision on reusing Zebratlas's
 * generator; this is what they will fall back to.
 */
export default function InitialsAvatar({ name, size = "md", className }: { name: string; size?: "md" | "lg"; className?: string }) {
  return (
    <span aria-hidden="true" className={classNames("app-avatar", size === "lg" ? "app-avatar-lg" : "app-avatar-md", className)}>
      {initials(name)}
    </span>
  );
}
