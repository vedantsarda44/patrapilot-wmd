import { useEffect, useRef, useState } from 'react';
import { ArrowCounterClockwise } from '@phosphor-icons/react';
import land from './worldLand.json';

const radians = Math.PI / 180;
const points = [];
for (let index = 0; index < land.length; index += 2) {
  const lon = land[index] * radians;
  const lat = land[index + 1] * radians;
  points.push([Math.cos(lat) * Math.cos(lon), Math.cos(lat) * Math.sin(lon), Math.sin(lat)]);
}

function frame(ctx, progress) {
  const width = 570, height = 392, radius = 145, cx = 224, cy = 196;
  ctx.clearRect(0, 0, width, height);
  const center = (28 + 24 * progress) * radians;
  const tilt = 21 * radians;
  const [a, b, c, d] = [Math.cos(center), Math.sin(center), Math.cos(tilt), Math.sin(tilt)];
  const globe = ctx.createRadialGradient(cx - 46, cy - 57, 8, cx, cy, radius + 5);
  globe.addColorStop(0, '#354f6c');
  globe.addColorStop(0.7, '#182a43');
  globe.addColorStop(1, '#111c2e');

  const glow = ctx.createRadialGradient(cx, cy, radius * 0.68, cx, cy, radius * 1.34);
  glow.addColorStop(0, '#7799bc55');
  glow.addColorStop(1, '#7799bc00');
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, width, height);
  ctx.beginPath();
  ctx.arc(cx, cy, radius, 0, Math.PI * 2);
  ctx.fillStyle = globe;
  ctx.fill();
  ctx.strokeStyle = '#64829b';
  ctx.lineWidth = 1;
  ctx.stroke();

  function project(x, y, z) {
    const front = x * a + y * b;
    return [cx + radius * (y * a - x * b), cy - radius * (z * c - front * d), front * c + z * d];
  }
  for (const point of points) {
    const [x, y, z] = project(...point);
    if (z < 0) continue;
    ctx.globalAlpha = 0.18 + z * 0.64;
    ctx.fillStyle = '#99c5da';
    ctx.fillRect(x, y, 1.9, 1.9);
  }
  ctx.globalAlpha = 1;
  const mark = (lon, lat) => project(
    Math.cos(lat * radians) * Math.cos(lon * radians),
    Math.cos(lat * radians) * Math.sin(lon * radians),
    Math.sin(lat * radians),
  );
  const [sx, sy] = mark(2, 49);
  const [ex, ey] = mark(77, 28);
  const mx = (sx + ex) / 2;
  const my = Math.min(sy, ey) - 97;
  const at = (t) => [(1 - t) ** 2 * sx + 2 * (1 - t) * t * mx + t ** 2 * ex,
    (1 - t) ** 2 * sy + 2 * (1 - t) * t * my + t ** 2 * ey];

  ctx.lineWidth = 1.2;
  ctx.strokeStyle = '#e7ae6fbd';
  ctx.setLineDash([3, 5]);
  ctx.beginPath();
  ctx.moveTo(sx, sy);
  ctx.quadraticCurveTo(mx, my, ex, ey);
  ctx.stroke();
  ctx.setLineDash([]);

  const flight = Math.min(1, progress / 0.87);
  const [x, y] = at(flight);
  const [nx, ny] = at(flight + 0.002);
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(Math.atan2(ny - y, nx - x));
  ctx.scale(1 - flight * 0.22, 1 - flight * 0.22);
  ctx.fillStyle = '#ffd394';
  ctx.beginPath();
  ctx.moveTo(15, 0); ctx.lineTo(-10, -9); ctx.lineTo(-5, -1); ctx.lineTo(-10, 7);
  ctx.closePath();
  ctx.fill();
  ctx.restore();

  const arrived = progress >= 0.87;
  const markerRadius = arrived ? 7 + (progress - 0.87) * 55 : 6;
  ctx.beginPath();
  ctx.arc(ex, ey, markerRadius, 0, 2 * Math.PI);
  ctx.strokeStyle = '#ffd394';
  ctx.stroke();
  ctx.beginPath();
  ctx.moveTo(ex + markerRadius, ey);
  ctx.lineTo(ex + 43, ey + 34);
  ctx.lineTo(414, ey + 34);
  ctx.stroke();
  ctx.font = '600 22px Outfit Variable, Segoe UI, sans-serif';
  ctx.fillStyle = '#f9ebd8';
  ctx.fillText('PatraPilot', 428, ey + 40);
}

export function PassportGlobe({ replay = false }) {
  const canvas = useRef(null);
  const [flight, setFlight] = useState(0);
  useEffect(() => {
    const context = canvas.current?.getContext('2d');
    if (!context) return;
    context.setTransform(2, 0, 0, 2, 0, 0);
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    let request;
    let start;
    function draw(timestamp) {
      start ??= timestamp;
      const progress = Math.min(1, (timestamp - start) / 3000);
      frame(context, progress);
      if (progress < 1) request = requestAnimationFrame(draw);
    }
    function update() {
      cancelAnimationFrame(request);
      start = undefined;
      if (motion.matches) frame(context, 1);
      else request = requestAnimationFrame(draw);
    }
    update();
    motion.addEventListener('change', update);
    return () => {
      cancelAnimationFrame(request);
      motion.removeEventListener('change', update);
    };
  }, [flight]);

  return <>
    <div className="passport-globe"><canvas ref={canvas} width={1140} height={784} aria-hidden="true" /></div>
    {replay && <button type="button" className="icon-button replay-flight" aria-label="Replay the flight animation"
      onClick={() => setFlight((value) => value + 1)}><ArrowCounterClockwise size={18} /></button>}
  </>;
}
