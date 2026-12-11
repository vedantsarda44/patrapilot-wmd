import { useEffect, useRef } from 'react';
import land from './worldLand.json';

const radians = Math.PI / 180;
const points = [];
for (let index = 0; index < land.length; index += 2) {
  const lon = land[index] * radians;
  const lat = land[index + 1] * radians;
  points.push([Math.cos(lat) * Math.cos(lon), Math.cos(lat) * Math.sin(lon), Math.sin(lat)]);
}

const clamp = (value) => Math.max(0, Math.min(1, value));
const easeInOut = (value) => {
  const t = clamp(value);
  return t * t * (3 - 2 * t);
};

function frame(ctx, progress) {
  const width = 570, height = 392, radius = 185, cx = 224, cy = 196;
  ctx.clearRect(0, 0, width, height);

  const turn = easeInOut(progress);
  const center = (18 + 34 * turn) * radians;
  const tilt = 21 * radians;
  const [a, b, c, d] = [Math.cos(center), Math.sin(center), Math.cos(tilt), Math.sin(tilt)];
  const project = (x, y, z) => {
    const front = x * a + y * b;
    return [cx + radius * (y * a - x * b), cy - radius * (z * c - front * d), front * c + z * d];
  };
  const locate = (lon, lat) => project(
    Math.cos(lat * radians) * Math.cos(lon * radians),
    Math.cos(lat * radians) * Math.sin(lon * radians),
    Math.sin(lat * radians),
  );

  const glow = ctx.createRadialGradient(cx, cy, radius * .72, cx, cy, radius * 1.5);
  glow.addColorStop(0, '#52d7c23c');
  glow.addColorStop(.72, '#52d7c21c');
  glow.addColorStop(1, '#52d7c200');
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, width, height);

  // A quiet orbital contour gives the route a sense of place without competing with the copy.
  ctx.beginPath();
  ctx.ellipse(cx, cy, radius + 10, radius * .42, -.18, 0, Math.PI * 2);
  ctx.strokeStyle = '#a8e7de45';
  ctx.lineWidth = 1;
  ctx.stroke();

  const globe = ctx.createRadialGradient(cx - 52, cy - 61, 6, cx, cy, radius + 8);
  globe.addColorStop(0, '#557f88');
  globe.addColorStop(.66, '#214858');
  globe.addColorStop(1, '#102b3c');
  ctx.beginPath();
  ctx.arc(cx, cy, radius, 0, Math.PI * 2);
  ctx.fillStyle = globe;
  ctx.fill();
  ctx.strokeStyle = '#a8d5d07a';
  ctx.lineWidth = 1.1;
  ctx.stroke();

  ctx.save();
  ctx.beginPath();
  ctx.arc(cx, cy, radius - .5, 0, Math.PI * 2);
  ctx.clip();

  // Fine graticule lines make the globe read as a sphere, not a flat map tile.
  ctx.lineWidth = .65;
  ctx.strokeStyle = '#d1f1eb25';
  function drawVisibleCurve(samples) {
    let drawing = false;
    ctx.beginPath();
    for (const [x, y, depth] of samples) {
      if (depth < 0) { drawing = false; continue; }
      if (drawing) ctx.lineTo(x, y);
      else { ctx.moveTo(x, y); drawing = true; }
    }
    ctx.stroke();
  }
  for (const lat of [-60, -30, 0, 30, 60]) {
    const samples = [];
    for (let lon = -180; lon <= 180; lon += 3) samples.push(locate(lon, lat));
    drawVisibleCurve(samples);
  }
  for (const lon of [-135, -90, -45, 0, 45, 90, 135]) {
    const samples = [];
    for (let lat = -87; lat <= 87; lat += 3) samples.push(locate(lon, lat));
    drawVisibleCurve(samples);
  }

  for (const [x, y, depth] of points) {
    const [px, py, visible] = project(x, y, depth);
    if (visible < 0) continue;
    ctx.globalAlpha = .2 + visible * .57;
    ctx.fillStyle = '#b6f0e2';
    ctx.fillRect(px, py, 2, 2);
  }
  ctx.globalAlpha = 1;
  ctx.restore();

  const [sx, sy] = locate(2, 49);
  const [ex, ey] = locate(77, 28);
  const controlX = (sx + ex) / 2;
  const controlY = Math.min(sy, ey) - 86;
  const routePoint = (t) => [
    (1 - t) ** 2 * sx + 2 * (1 - t) * t * controlX + t ** 2 * ex,
    (1 - t) ** 2 * sy + 2 * (1 - t) * t * controlY + t ** 2 * ey,
  ];

  // The full arc is a quiet guide; the amber trace follows the paper plane in real time.
  ctx.beginPath();
  ctx.moveTo(sx, sy);
  ctx.quadraticCurveTo(controlX, controlY, ex, ey);
  ctx.setLineDash([2, 6]);
  ctx.strokeStyle = '#ffd39461';
  ctx.lineWidth = 1.25;
  ctx.stroke();
  ctx.setLineDash([]);

  const flight = easeInOut((progress - .08) / .72);
  if (progress > .08) {
    const steps = Math.max(2, Math.round(flight * 72));
    ctx.beginPath();
    for (let index = 0; index <= steps; index += 1) {
      const [x, y] = routePoint(flight * index / steps);
      if (index === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = flight >= .995 ? '#ffd394b8' : '#ffd394';
    ctx.lineWidth = 2.15;
    ctx.shadowColor = '#ffd3949c';
    ctx.shadowBlur = flight >= .995 ? 5 : 9;
    ctx.stroke();
    ctx.shadowBlur = 0;

    if (flight < .995) {
      const [x, y] = routePoint(flight);
      const [nextX, nextY] = routePoint(Math.min(1, flight + .004));
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(Math.atan2(nextY - y, nextX - x));
      ctx.shadowColor = '#ffd394';
      ctx.shadowBlur = 13;
      ctx.fillStyle = '#fff4dc';
      ctx.strokeStyle = '#f1c77b';
      ctx.lineWidth = 1.15;
      ctx.beginPath();
      ctx.moveTo(10, 0);
      ctx.lineTo(-8, -7);
      ctx.lineTo(-3, -.8);
      ctx.lineTo(-8, 7);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.shadowBlur = 0;
      ctx.beginPath();
      ctx.moveTo(-3, -.8); ctx.lineTo(2.8, 1.2); ctx.lineTo(10, 0);
      ctx.strokeStyle = '#8d6037';
      ctx.lineWidth = .85;
      ctx.stroke();
      ctx.restore();
    }
  }

  const landed = easeInOut((progress - .76) / .18);
  const pulse = progress >= 1 ? .68 : landed > 0 ? (Math.sin(progress * 34) + 1) / 2 : 0;
  ctx.beginPath();
  ctx.arc(ex, ey, 5.5 + pulse * 4.5, 0, Math.PI * 2);
  ctx.strokeStyle = `rgba(255, 211, 148, ${.34 + landed * .51})`;
  ctx.lineWidth = 1.3;
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(ex, ey, 2.5, 0, Math.PI * 2);
  ctx.fillStyle = '#fff0d2';
  ctx.fill();

  const labelX = Math.min(width - 115, ex + 35);
  const labelY = ey + 35;
  ctx.beginPath();
  ctx.moveTo(ex + 8, ey + 7);
  ctx.lineTo(labelX - 7, labelY - 3);
  ctx.lineTo(labelX, labelY - 3);
  ctx.strokeStyle = `rgba(255, 211, 148, ${.4 + landed * .45})`;
  ctx.lineWidth = 1;
  ctx.stroke();
  ctx.globalAlpha = .54 + landed * .46;
  ctx.font = '700 18px "Outfit Variable", Segoe UI, sans-serif';
  ctx.fillStyle = '#f4d3a8';
  ctx.fillText('PatraPilot', labelX, labelY + 4);
  ctx.globalAlpha = 1;
}

export function PassportGlobe({ onLand, staticArrival = false }) {
  const canvas = useRef(null);
  const onLandRef = useRef(onLand);

  useEffect(() => { onLandRef.current = onLand; }, [onLand]);

  useEffect(() => {
    const context = canvas.current?.getContext('2d');
    if (!context) {
      if (!staticArrival) onLandRef.current?.();
      return undefined;
    }
    context.setTransform(2, 0, 0, 2, 0, 0);
    if (staticArrival) {
      frame(context, 1);
      return undefined;
    }

    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    let request;
    let start;
    let landed = false;
    function land() {
      if (landed) return;
      landed = true;
      onLandRef.current?.();
    }
    function draw(timestamp) {
      start ??= timestamp;
      const progress = Math.min(1, (timestamp - start) / 2600);
      frame(context, progress);
      if (progress < 1) request = requestAnimationFrame(draw);
      else land();
    }
    function update() {
      cancelAnimationFrame(request);
      start = undefined;
      if (motion.matches) { frame(context, 1); land(); }
      else request = requestAnimationFrame(draw);
    }
    update();
    motion.addEventListener('change', update);
    return () => {
      cancelAnimationFrame(request);
      motion.removeEventListener('change', update);
    };
  }, [staticArrival]);

  return <div className={`passport-globe${staticArrival ? ' is-static-arrival' : ''}`}>
    <canvas ref={canvas} width={1140} height={784} aria-hidden="true" />
  </div>;
}
