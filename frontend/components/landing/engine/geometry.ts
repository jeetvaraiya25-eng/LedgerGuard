/**
 * Layout of the reconciliation engine stage, in stage pixels.
 *
 * "wide" lays the rails out left to right: three source rails feed the engine from the left,
 * and two exits leave it on the right. "narrow" stacks the records above the engine and the
 * two destinations below it, for phones and portrait tablets.
 */

export type Point = { x: number; y: number }

export type Geometry = {
  mode: "wide" | "narrow"
  width: number
  height: number
  engine: { cx: number; cy: number; w: number; h: number }
  /** Paths for the bank, ledger and invoice rails, in that order. */
  rails: string[]
  /** Where a record chip stops and waits on each rail, as an x (wide) or y (narrow) value. */
  stops: Point[]
  exits: { authorized: string; review: string }
  destinations: { authorized: Point; review: Point }
  /** Labels for the source rails. */
  railLabels: Point[]
  readout: { cx: number; top: number; w: number }
  chip: { w: number; h: number; resultW: number }
  /** Vertical offset of a second record waiting on the invoice rail. */
  stackOffset: number
  /** Vertical step between chips docked in the review queue. */
}

export const ENGINE_ASPECT = 1027 / 525

export function geometry(width: number, height: number, mode: "wide" | "narrow"): Geometry {
  return mode === "wide" ? wide(width, height) : narrow(width)
}

function wide(W: number, H: number): Geometry {
  const ew = Math.min(0.34 * W, 0.5 * H * ENGINE_ASPECT, 540)
  const eh = ew / ENGINE_ASPECT
  const cx = 0.5 * W
  const cy = 0.41 * H
  const inlet = { x: cx - ew * 0.36, y: cy }
  const outlet = { x: cx + ew * 0.36, y: cy }
  const lanes = [cy - 0.17 * H, cy, cy + 0.17 * H]
  const bend = 0.3 * W
  const chipW = Math.min(230, Math.max(190, 0.16 * W))
  const rails = lanes.map(
    (y) => `M ${-chipW} ${y} L ${bend} ${y} C ${bend + 0.09 * W} ${y} ${inlet.x - 0.07 * W} ${inlet.y} ${inlet.x} ${inlet.y}`,
  )
  const auth = { x: 0.865 * W, y: cy - 0.17 * H }
  const review = { x: 0.865 * W, y: cy + 0.1 * H }
  const exit = (to: Point) =>
    `M ${outlet.x} ${outlet.y} C ${outlet.x + 0.07 * W} ${outlet.y} ${to.x - 0.2 * W} ${to.y} ${to.x - 0.1 * W} ${to.y} L ${to.x} ${to.y}`
  return {
    mode: "wide",
    width: W,
    height: H,
    engine: { cx, cy, w: ew, h: eh },
    rails,
    stops: lanes.map((y) => ({ x: bend - chipW * 0.62, y })),
    exits: { authorized: exit(auth), review: exit(review) },
    destinations: { authorized: auth, review },
    railLabels: lanes.map((y) => ({ x: Math.max(24, 0.045 * W), y: y - 62 })),
    readout: { cx, top: cy + eh / 2 + 0.035 * H, w: Math.min(440, 0.34 * W) },
    chip: { w: chipW, h: 54, resultW: Math.min(240, Math.max(200, 0.165 * W)) },
    stackOffset: 62,
  }
}

function narrow(W: number): Geometry {
  const chipW = Math.min(320, W - 48)
  const lanes = [28, 86, 144]
  const ew = Math.min(0.8 * W, 380)
  const eh = ew / ENGINE_ASPECT
  const cx = 0.5 * W
  const cy = 262 + eh / 2
  const inlet = { x: cx, y: cy - eh * 0.2 }
  const outlet = { x: cx, y: cy + eh * 0.32 }
  const rails = lanes.map((y) => `M ${-chipW} ${y} L ${cx} ${y} L ${cx} ${inlet.y}`)
  const resultW = Math.min(176, 0.45 * W)
  const destY = cy + eh / 2 + 96
  const auth = { x: Math.max(resultW / 2 + 12, 0.27 * W), y: destY }
  const review = { x: Math.min(W - resultW / 2 - 12, 0.73 * W), y: destY }
  const exit = (to: Point) => `M ${outlet.x} ${outlet.y} C ${outlet.x} ${outlet.y + 70} ${to.x} ${to.y - 80} ${to.x} ${to.y}`
  return {
    mode: "narrow",
    width: W,
    height: destY + 25 + 14 + 44,
    engine: { cx, cy, w: ew, h: eh },
    rails,
    stops: lanes.map((y) => ({ x: cx, y })),
    exits: { authorized: exit(auth), review: exit(review) },
    destinations: { authorized: auth, review },
    railLabels: [],
    readout: { cx, top: 0, w: Math.min(440, W - 40) },
    chip: { w: chipW, h: 50, resultW },
    stackOffset: 58,
  }
}
