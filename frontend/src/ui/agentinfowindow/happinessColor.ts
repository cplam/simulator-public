// Utility: map happiness (-1..1) to a single solid color.
type RGB = [number, number, number];
const BLUE: RGB = [0x3b, 0x82, 0xf6];
const GRAY: RGB = [0x9c, 0xa3, 0xaf];
const YELLOW: RGB = [0xf5, 0x9e, 0x0b];
const lerp = (a: number, b: number, t: number) => Math.round(a + (b - a) * t);
const palette: Record<string, string> = (() => {
  const m: Record<string, string> = {};
  for (let i = -10; i <= 10; i++) {
    const v = i / 10;
    const mag = Math.abs(v);
    const eased = Math.pow(mag, 1.5); // keep near zero more neutral
    if (v < 0) {
      const t = eased;
      m[v.toFixed(1)] =
        `rgb(${lerp(BLUE[0], GRAY[0], t)},${lerp(BLUE[1], GRAY[1], t)},${lerp(BLUE[2], GRAY[2], t)})`;
    } else if (v > 0) {
      const t = eased;
      m[v.toFixed(1)] =
        `rgb(${lerp(GRAY[0], YELLOW[0], t)},${lerp(GRAY[1], YELLOW[1], t)},${lerp(GRAY[2], YELLOW[2], t)})`;
    } else {
      m[v.toFixed(1)] = `rgb(${GRAY[0]},${GRAY[1]},${GRAY[2]})`;
    }
  }
  return m;
})();
export function happinessColor(h: number) {
  const c = Math.max(-1, Math.min(1, h || 0));
  const key = (Math.round(c * 10) / 10).toFixed(1);
  return palette[key] || palette["0.0"];
}
export function getHappinessPalette() {
  return palette;
}
