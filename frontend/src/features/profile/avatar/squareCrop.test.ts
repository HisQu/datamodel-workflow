import { describe, expect, it } from "vitest";
import { initialFrame, MAXIMUM_ZOOM, movedFrame, sourceSquare, zoomedFrame } from "./squareCrop";

const VIEWPORT = 200;
const LANDSCAPE = { width: 800, height: 400 };

describe("the kept square of a picture", () => {
  it("never drags the picture off the viewport", () => {
    const start = initialFrame(LANDSCAPE, VIEWPORT);
    expect(sourceSquare(movedFrame(start, LANDSCAPE, VIEWPORT, 10_000, 10_000), LANDSCAPE, VIEWPORT)).toEqual({
      left: 0,
      top: 0,
      size: 400,
    });
    expect(sourceSquare(movedFrame(start, LANDSCAPE, VIEWPORT, -10_000, 0), LANDSCAPE, VIEWPORT).left).toBe(400);
  });

  it("zooms about the centre, within its bounds", () => {
    const zoomed = zoomedFrame(initialFrame(LANDSCAPE, VIEWPORT), LANDSCAPE, VIEWPORT, 2);
    expect(sourceSquare(zoomed, LANDSCAPE, VIEWPORT)).toEqual({ left: 300, top: 100, size: 200 });
    expect(zoomedFrame(zoomed, LANDSCAPE, VIEWPORT, 99).zoom).toBe(MAXIMUM_ZOOM);
    // Zooming back out pulls a moved picture back over the viewport.
    const moved = movedFrame(zoomed, LANDSCAPE, VIEWPORT, 0, 200);
    expect(sourceSquare(zoomedFrame(moved, LANDSCAPE, VIEWPORT, 1), LANDSCAPE, VIEWPORT)).toMatchObject({
      top: 0,
      size: 400,
    });
    // starts centred, just covering the viewport.
    {
      const frame = initialFrame(LANDSCAPE, VIEWPORT);
      expect(sourceSquare(frame, LANDSCAPE, VIEWPORT)).toEqual({ left: 200, top: 0, size: 400 });
    }
  });
});
