export interface AnnotationLabelOption {
  name: string;
  backgroundColor: string;
  textColor: string;
  borderColor: string;
  ringColor: string;
  barColor: string;
}

function hashLabelName(labelName: string): number {
  let hash = 2166136261;
  for (let index = 0; index < labelName.length; index += 1) {
    hash ^= labelName.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

/**
 * generate a color scheme for an annotation label based on its name by hashing it to a hue value and using that to generate HSL colors. Note that since this is agnostic to the current label-list, deprecated labels will still be assigned a color scheme, but they will not be displayed in the label selection dropdown.
 * @param labelName the name of the annotation label
 * @returns the color scheme for the annotation label
 */
export function getAnnotationLabelOption(labelName: string): AnnotationLabelOption {
  const normalizedName = labelName || "Annotation";
  const hash = hashLabelName(normalizedName);
  const hue = hash % 360;

  return {
    name: normalizedName,
    backgroundColor: `hsl(${hue} 82% 94%)`,
    textColor: `hsl(${hue} 72% 24%)`,
    borderColor: `hsl(${hue} 70% 78%)`,
    ringColor: `hsl(${hue} 72% 70%)`,
    barColor: `hsl(${hue} 72% 46%)`,
  };
}

export function createAnnotationLabelOptions(
  labelNames: readonly string[]
): AnnotationLabelOption[] {
  return labelNames.map(getAnnotationLabelOption);
}
