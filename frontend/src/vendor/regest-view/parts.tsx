/** The app's parts, as the view's files draw them (`host.ts`): each is the app's own, handed over once. */
import { host, type AppButtonProps, type ChipProps, type IconButtonProps, type OptionLabelProps, type SegmentedControlProps } from "./host";

export function AppButton(props: AppButtonProps) {
  return host().AppButton(props);
}

export function IconButton(props: IconButtonProps) {
  return host().IconButton(props);
}

export function Chip(props: ChipProps) {
  return host().Chip(props);
}

export function OptionLabel(props: OptionLabelProps) {
  return host().OptionLabel(props);
}

export function SegmentedControl<K extends string>(props: SegmentedControlProps<K>) {
  return host().SegmentedControl(props);
}
