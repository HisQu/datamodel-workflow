import { useEffect, useState } from "react";

/**
 * Pictures a person chooses, decoded and drawn again by the browser before they are sent: the
 * avatar keeps a square of one (F14), a problem report fits each into a bound (F13). Any format
 * the browser can show will do; what is sent is WebP where the browser writes it and PNG
 * otherwise, two of the formats the server takes.
 */

/** In the picture's own pixels. */
export interface PictureSize {
  readonly width: number;
  readonly height: number;
}

/** A part of a picture, in its own pixels. */
export interface PictureArea extends PictureSize {
  readonly left: number;
  readonly top: number;
}

export type DecodedPicture =
  | { readonly status: "loading" }
  | { readonly status: "failed" }
  | { readonly status: "ready"; readonly image: HTMLImageElement; readonly size: PictureSize };

/** The file, decoded; its address lives while the caller is mounted for this file. */
export function useDecodedPicture(file: File): DecodedPicture {
  const [loaded, setLoaded] = useState<DecodedPicture>({ status: "loading" });
  useEffect(() => {
    const url = URL.createObjectURL(file);
    let current = true;
    decoded(url).then(
      (image) => {
        if (current) setLoaded({ status: "ready", image, size: sizeOf(image) });
      },
      () => {
        if (current) setLoaded({ status: "failed" });
      },
    );
    return () => {
      current = false;
      URL.revokeObjectURL(url);
    };
  }, [file]);
  return loaded;
}

/** The file scaled down, never up, so its longer side is at most `longestSide`. Rejects what the browser cannot read. */
export async function fittedPicture(file: Blob, longestSide: number): Promise<Blob> {
  const url = URL.createObjectURL(file);
  try {
    const image = await decoded(url);
    const size = sizeOf(image);
    const scale = Math.min(1, longestSide / Math.max(size.width, size.height));
    const output = {
      width: Math.max(1, Math.round(size.width * scale)),
      height: Math.max(1, Math.round(size.height * scale)),
    };
    return await drawnPicture(image, { left: 0, top: 0, ...size }, output);
  } finally {
    URL.revokeObjectURL(url);
  }
}

/** `area` of the picture, drawn at `output` size and encoded. */
export function drawnPicture(image: HTMLImageElement, area: PictureArea, output: PictureSize): Promise<Blob> {
  const canvas = document.createElement("canvas");
  canvas.width = output.width;
  canvas.height = output.height;
  const context = canvas.getContext("2d");
  if (context === null) {
    return Promise.reject(new Error("This browser cannot draw the picture."));
  }
  context.imageSmoothingQuality = "high";
  context.drawImage(image, area.left, area.top, area.width, area.height, 0, 0, output.width, output.height);
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => {
        if (blob === null) reject(new Error("This browser cannot encode the picture."));
        else resolve(blob);
      },
      "image/webp",
      0.9,
    );
  });
}

function decoded(url: string): Promise<HTMLImageElement> {
  const image = new Image();
  image.src = url;
  return image.decode().then(() => image);
}

function sizeOf(image: HTMLImageElement): PictureSize {
  return { width: image.naturalWidth, height: image.naturalHeight };
}
