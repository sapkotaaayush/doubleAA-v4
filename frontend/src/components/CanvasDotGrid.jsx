// Lightweight animated dot-grid background. Pure 2D canvas — no three.js.
// Renders a grid of dots where each dot's opacity is modulated by a
// slow-drifting noise field, giving the surface a subtle "breathing" feel
// similar to the reference sign-in component, at ~0% of the dependency weight.

import { useEffect, useRef } from "react";

export default function CanvasDotGrid({ className = "" }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    let raf = 0;

    // Settings — tuned by eye for subtle motion behind the login card.
    const CELL = 28;
    const DOT = 1.2;
    const BASE_OPACITY = 0.08;
    const WAVE_AMPLITUDE = 0.18;

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = canvas.offsetWidth * dpr;
      canvas.height = canvas.offsetHeight * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const draw = (t) => {
      const w = canvas.offsetWidth;
      const h = canvas.offsetHeight;
      ctx.clearRect(0, 0, w, h);

      const time = t * 0.0004;
      const cols = Math.ceil(w / CELL);
      const rows = Math.ceil(h / CELL);

      for (let i = 0; i <= cols; i++) {
        for (let j = 0; j <= rows; j++) {
          const x = i * CELL;
          const y = j * CELL;
          // Radial distance from a moving "pulse center" — gives the grid
          // a soft breathing wave without needing actual Perlin noise.
          const cx = w * 0.5 + Math.sin(time * 1.3) * w * 0.25;
          const cy = h * 0.5 + Math.cos(time * 0.9) * h * 0.25;
          const dist = Math.hypot(x - cx, y - cy);
          const wave = Math.sin(dist * 0.012 - time * 3);
          const opacity = Math.max(
            0,
            BASE_OPACITY + wave * WAVE_AMPLITUDE
          );
          ctx.fillStyle = `rgba(255,255,255,${opacity})`;
          ctx.beginPath();
          ctx.arc(x, y, DOT, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      raf = requestAnimationFrame(draw);
    };

    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);
    raf = requestAnimationFrame(draw);

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      className={`absolute inset-0 w-full h-full ${className}`}
      aria-hidden="true"
    />
  );
}
