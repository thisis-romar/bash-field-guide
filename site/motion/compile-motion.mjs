import { readFileSync, writeFileSync } from 'node:fs';
import { linkHorizontal, linkVertical } from 'd3-shape';
import { gsap } from 'gsap';

const steps = 24;
const precision = (value) => Number(value.toFixed(5));
const points = (callback) =>
  Array.from({ length: steps + 1 }, (_, i) => callback(i / steps));

// A clocked timeline can also be scrubbed backwards when reviewing a scene.
// Export the curves so the video renderer can consume the same motion offline.
const value = { enter: 0, travel: 0, draw: 0 };
const clock = gsap.timeline({ paused: true });
clock
  .to(value, { enter: 1, ease: 'power3.out', duration: 1 }, 0)
  .to(value, { travel: 1, ease: 'power2.inOut', duration: 1 }, 0)
  .to(value, { draw: 1, ease: 'sine.inOut', duration: 1 }, 0);
const keyframes = points((time) => {
  clock.seek(time);
  return Object.fromEntries(
    ['enter', 'travel', 'draw'].map((key) => [key, precision(value[key])]),
  );
});
clock.kill();
gsap.ticker.sleep();

function route(layout) {
  let controls;
  layout.context({
    moveTo() {},
    bezierCurveTo(x1, y1, x2, y2) {
      controls = [x1, y1, x2, y2];
    },
  })({ source: [0, 0], target: [1, 1] });
  const [x1, y1, x2, y2] = controls;
  // Both the cable and the travelling token use the same cubic curve.
  return points((t) => {
    const q = 1 - t;
    return [
      precision(3 * q * q * t * x1 + 3 * q * t * t * x2 + t * t * t),
      precision(3 * q * q * t * y1 + 3 * q * t * t * y2 + t * t * t),
    ];
  });
}

const motion = {
  ease: Object.fromEntries(
    Object.keys(keyframes[0]).map((key) => [
      key,
      keyframes.map((frame) => frame[key]),
    ]),
  ),
  routes: {
    horizontal: route(linkHorizontal()),
    vertical: route(linkVertical()),
  },
};
const output = new URL('motion-primitives.json', import.meta.url);
const json = JSON.stringify(motion) + '\n';
if (process.argv.includes('--check')) {
  if (readFileSync(output, 'utf8') !== json) {
    throw Error(
      'Regenerate motion-primitives.json with npm run build:primitives',
    );
  }
} else {
  writeFileSync(output, json);
}
