import { useState } from "react";
import { useTranslation } from "react-i18next";
import { TrashIcon } from "@heroicons/react/24/outline";
import IconButton from "../buttons/IconButton";
import ModalShell from "../overlays/ModalShell";

export interface StripImage {
  /** Stable while the picture is listed. */
  readonly key: string;
  readonly src: string;
}

interface ImageStripProps {
  images: readonly StripImage[];
  /** Offers to remove each picture where given. */
  onRemove?: (key: string) => void;
  disabled?: boolean;
}

/**
 * Pictures as a row of small previews, named by their place ("Picture 2"); a click opens one
 * at full size in the dialog frame. Shows nothing while there are none.
 */
export default function ImageStrip({ images, onRemove, disabled = false }: ImageStripProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState<{ image: StripImage; name: string } | null>(null);
  if (images.length === 0) return null;
  return (
    <>
      <ul className="flex flex-wrap gap-2">
        {images.map((image, index) => {
          const name = t("common.pictures.name", { number: index + 1 });
          return (
            <li key={image.key} className="flex items-start gap-1">
              <button
                type="button"
                aria-label={name}
                aria-haspopup="dialog"
                className="app-card-muted overflow-hidden"
                onClick={() => {
                  setOpen({ image, name });
                }}
              >
                {/* Its name shows in its place if it can't be loaded. */}
                <img src={image.src} alt={name} className="block h-16 w-24 object-cover text-xs" />
              </button>
              {onRemove === undefined ? null : (
                <IconButton
                  label={t("common.pictures.remove", { name })}
                  disabled={disabled}
                  onClick={() => {
                    onRemove(image.key);
                  }}
                  className="app-action-link-danger p-1"
                >
                  <TrashIcon className="h-4 w-4" aria-hidden="true" />
                </IconButton>
              )}
            </li>
          );
        })}
      </ul>
      {open === null ? null : (
        <ModalShell
          title={open.name}
          onClose={() => {
            setOpen(null);
          }}
          closeOnOutsideClick
          size="6xl"
        >
          <img src={open.image.src} alt={open.name} className="mx-auto block max-h-[75vh] max-w-full" />
        </ModalShell>
      )}
    </>
  );
}
