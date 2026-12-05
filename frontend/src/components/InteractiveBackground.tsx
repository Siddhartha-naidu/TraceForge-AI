"use client";

import React, { useEffect, useRef } from "react";

interface NodePoint {
  baseX: number;
  baseY: number;
  vx: number;
  vy: number;
}

const STATIC_NODES: NodePoint[] = [
  { baseX: 0.12, baseY: 0.18, vx: 0.25, vy: 0.18 },
  { baseX: 0.28, baseY: 0.14, vx: -0.18, vy: 0.22 },
  { baseX: 0.45, baseY: 0.24, vx: 0.15, vy: -0.2 },
  { baseX: 0.72, baseY: 0.16, vx: -0.22, vy: 0.15 },
  { baseX: 0.88, baseY: 0.28, vx: -0.15, vy: -0.22 },
  { baseX: 0.18, baseY: 0.56, vx: 0.2, vy: -0.15 },
  { baseX: 0.52, baseY: 0.62, vx: -0.16, vy: 0.2 },
  { baseX: 0.82, baseY: 0.68, vx: 0.18, vy: -0.18 },
  { baseX: 0.34, baseY: 0.84, vx: -0.2, vy: -0.14 },
  { baseX: 0.68, baseY: 0.86, vx: 0.16, vy: 0.18 },
];

const EDGES: Array<[number, number]> = [
  [0, 1],
  [1, 2],
  [2, 3],
  [3, 4],
  [0, 5],
  [2, 6],
  [4, 7],
  [5, 8],
  [6, 8],
  [6, 9],
  [7, 9],
];

export function InteractiveBackground() {
  const spotlightRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const mouseRef = useRef({ x: 0.5, y: 0.35, px: 0, py: 0, active: false });

  useEffect(() => {
    let rafId = 0;
    let t = 0;

    const handleMove = (e: MouseEvent) => {
      mouseRef.current.px = e.clientX;
      mouseRef.current.py = e.clientY;
      mouseRef.current.x = e.clientX / Math.max(window.innerWidth, 1);
      mouseRef.current.y = e.clientY / Math.max(window.innerHeight, 1);
      mouseRef.current.active = true;
    };

    window.addEventListener("mousemove", handleMove, { passive: true });

    const resize = () => {
      const canvas = canvasRef.current;
      if (!canvas) return;
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    };
    resize();
    window.addEventListener("resize", resize);

    const render = () => {
      t += 0.008;
      const { px, py, x, y, active } = mouseRef.current;

      if (spotlightRef.current) {
        const sx = active ? px : window.innerWidth * 0.5;
        const sy = active ? py : window.innerHeight * 0.25;
        spotlightRef.current.style.background = `radial-gradient(620px circle at ${sx}px ${sy}px, rgba(99, 102, 241, 0.11), rgba(16, 185, 129, 0.04) 40%, transparent 72%)`;
      }

      const canvas = canvasRef.current;
      const ctx = canvas?.getContext("2d");
      if (canvas && ctx) {
        const w = canvas.width;
        const h = canvas.height;
        ctx.clearRect(0, 0, w, h);

        const coords = STATIC_NODES.map((n, i) => {
          const driftX = Math.sin(t + i * 1.1) * 14 * n.vx;
          const driftY = Math.cos(t * 0.9 + i * 0.8) * 14 * n.vy;
          const parallaxX = (x - 0.5) * 28 * (i % 2 === 0 ? 1 : -1);
          const parallaxY = (y - 0.5) * 24 * (i % 3 === 0 ? 1 : -1);
          return {
            cx: n.baseX * w + driftX + parallaxX,
            cy: n.baseY * h + driftY + parallaxY,
          };
        });

        ctx.lineWidth = 1;
        for (const [a, b] of EDGES) {
          const p1 = coords[a];
          const p2 = coords[b];
          ctx.strokeStyle = "rgba(99, 102, 241, 0.12)";
          ctx.beginPath();
          ctx.moveTo(p1.cx, p1.cy);
          ctx.lineTo(p2.cx, p2.cy);
          ctx.stroke();
        }

        for (const pt of coords) {
          ctx.fillStyle = "rgba(129, 140, 248, 0.35)";
          ctx.beginPath();
          ctx.arc(pt.cx, pt.cy, 2.2, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      rafId = requestAnimationFrame(render);
    };

    rafId = requestAnimationFrame(render);

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("mousemove", handleMove);
      window.removeEventListener("resize", resize);
    };
  }, []);

  return (
    <div className="fixed inset-0 -z-10 pointer-events-none overflow-hidden bg-[#09090b]">
      {/* Technical Dot Grid */}
      <div
        className="absolute inset-0 opacity-35"
        style={{
          backgroundImage:
            "radial-gradient(rgba(161, 161, 170, 0.22) 1px, transparent 1px)",
          backgroundSize: "24px 24px",
        }}
      />

      {/* Floating Aurora Blobs */}
      <div className="absolute -top-32 left-1/4 h-96 w-96 rounded-full bg-indigo-600/10 blur-3xl animate-pulse" />
      <div className="absolute bottom-0 right-1/5 h-80 w-80 rounded-full bg-emerald-500/8 blur-3xl animate-pulse" />

      {/* Cursor Spotlight */}
      <div ref={spotlightRef} className="absolute inset-0 transition-opacity duration-300" />

      {/* AST-style Connected Nodes */}
      <canvas ref={canvasRef} className="absolute inset-0 w-full h-full" />
    </div>
  );
}
