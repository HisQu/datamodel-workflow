import PersonAvatar, { type PersonAvatarSize } from "./PersonAvatar";

/**
 * The initials only. Use `PersonAvatar` with the person's ID, so their picture shows; this
 * stays only until P1's `shell/AccountMenu.tsx` switches to it, then it goes.
 */
export default function InitialsAvatar({ name, size, className }: { name: string; size?: PersonAvatarSize; className?: string }) {
  return <PersonAvatar userId={null} name={name} size={size} className={className} />;
}
