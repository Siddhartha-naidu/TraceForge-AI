"use client";

import React, { useEffect, useRef } from "react";

const GOOGLE_PALETTE = [
  "#4285F4", // Google Blue
  "#EA4335", // Google Red
  "#FBBC05", // Google Yellow
  "#34A853", // Google Green
  "#A855F7", // Violet accent
];

const NEBULA_ORBS = [
  { color: "rgba(66, 133, 244, 0.24)", radius: 260, orbitR: 52, speed: 0.7, phase: 0.0 },
  { color: "rgba(234, 67, 53, 0.22)", radius: 230, orbitR: 48, speed: 0.9, phase: 1.57 },
  { color: "rgba(251, 188, 5, 0.19)", radius: 210, orbitR: 44, speed: 0.8, phase: 3.14 },
  { color: "rgba(52, 168, 83, 0.22)", radius: 240, orbitR: 56, speed: 0.65, phase: 4.71 },
  { color: "rgba(168, 85, 247, 0.18)", radius: 220, orbitR: 38, speed: 0.55, phase: 2.3 },
];

interface NodePoint {
  baseX: number;
  baseY: number;
  vx: number;
  vy: number;
}

const AST_NODES: NodePoint[] = [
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

const AST_EDGES: Array<[number, number]> = [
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

interface Spark {
  x: number;
  y: number;
  vx: number;
  vy: number;
  size: number;
  alpha: number;
  decay: number;
  color: string;
}

interface TrailPoint {
  x: number;
  y: number;
  alpha: number;
  color: string;
}

function hexToRgba(hex: string, alpha: number): string {
  const clean = hex.replace("#", "");
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

export function InteractiveBackground() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const orbRefs = useRef<Array<HTMLDivElement | null>>([]);

  useEffect(() => {
    let rafId = 0;
    let time = 0;
    let colorIdx = 0;

    const target = {
      x: window.innerWidth * 0.5,
      y: window.innerHeight * 0.35,
      active: false,
    };
    const current = {
      x: window.innerWidth * 0.5,
      y: window.innerHeight * 0.35,
      prevX: window.innerWidth * 0.5,
      prevY: window.innerHeight * 0.35,
    };

    const sparks: Spark[] = [];
    const trail: TrailPoint[] = [];

    const spawnSpark = (
      x: number,
      y: number,
      color: string,
      speedScale = 1.0,
      sizeBase = 2.0
    ) => {
      if (sparks.length > 200) {
        sparks.shift();
      }
      const angle = Math.random() * Math.PI * 2;
      const speed = (0.35 + Math.random() * 1.45) * speedScale;
      sparks.push({
        x,
        y,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed - 0.15,
        size: sizeBase + Math.random() * 2.2,
        alpha: 0.78,
        decay: 0.016 + Math.random() * 0.018,
        color,
      });
    };

    const handleMouseMove = (e: MouseEvent) => {
      target.x = e.clientX;
      target.y = e.clientY;
      target.active = true;

      const dx = e.clientX - current.prevX;
      const dy = e.clientY - current.prevY;
      const dist = Math.hypot(dx, dy);

      if (dist > 4) {
        const activeColor = GOOGLE_PALETTE[colorIdx % GOOGLE_PALETTE.length];
        trail.push({
          x: e.clientX,
          y: e.clientY,
          alpha: 0.65,
          color: activeColor,
        });
        if (trail.length > 36) {
          trail.shift();
        }

        const count = dist > 24 ? 2 : 1;
        for (let i = 0; i < count; i++) {
          spawnSpark(
            e.clientX + (Math.random() - 0.5) * 10,
            e.clientY + (Math.random() - 0.5) * 10,
            GOOGLE_PALETTE[(colorIdx + i) % GOOGLE_PALETTE.length],
            0.9,
            1.6
          );
        }

        if (dist > 14) {
          colorIdx = (colorIdx + 1) % GOOGLE_PALETTE.length;
        }
        current.prevX = e.clientX;
        current.prevY = e.clientY;
      }
    };

    const handleClick = (e: MouseEvent) => {
      for (let i = 0; i < 12; i++) {
        spawnSpark(
          e.clientX,
          e.clientY,
          GOOGLE_PALETTE[i % GOOGLE_PALETTE.length],
          2.1,
          2.2
        );
      }
    };

    const resize = () => {
      const canvas = canvasRef.current;
      if (!canvas) return;
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    };

    resize();
    window.addEventListener("mousemove", handleMouseMove, { passive: true });
    window.addEventListener("click", handleClick, { passive: true });
    window.addEventListener("resize", resize);

    const render = () => {
      time += 0.016;

      // Smooth lerp toward target cursor position
      current.x += (target.x - current.x) * 0.11;
      current.y += (target.y - current.y) * 0.11;

      // Update orbiting multi-color nebula orbs around the lerped cursor
      NEBULA_ORBS.forEach((orb, idx) => {
        const el = orbRefs.current[idx];
        if (!el) return;
        const ox = Math.cos(time * orb.speed + orb.phase) * orb.orbitR;
        const oy = Math.sin(time * orb.speed * 0.85 + orb.phase) * orb.orbitR;
        const breathe = 1 + Math.sin(time * 1.4 + orb.phase) * 0.08;
        el.style.transform = `translate3d(${current.x + ox - orb.radius}px, ${current.y + oy - orb.radius}px, 0) scale(${breathe})`;
      });

      const canvas = canvasRef.current;
      const ctx = canvas?.getContext("2d");
      if (canvas && ctx) {
        const w = canvas.width;
        const h = canvas.height;
        ctx.clearRect(0, 0, w, h);

        // 1. Draw subtle AST node mesh that lights up near the cursor
        const nxNorm = current.x / Math.max(w, 1);
        const nyNorm = current.y / Math.max(h, 1);
        const activeColor = GOOGLE_PALETTE[colorIdx % GOOGLE_PALETTE.length];

        const coords = AST_NODES.map((n, i) => {
          const driftX = Math.sin(time * 0.6 + i * 1.1) * 14 * n.vx;
          const driftY = Math.cos(time * 0.55 + i * 0.8) * 14 * n.vy;
          const parallaxX = (nxNorm - 0.5) * 26 * (i % 2 === 0 ? 1 : -1);
          const parallaxY = (nyNorm - 0.5) * 22 * (i % 3 === 0 ? 1 : -1);
          const cx = n.baseX * w + driftX + parallaxX;
          const cy = n.baseY * h + driftY + parallaxY;
          const dCursor = Math.hypot(cx - current.x, cy - current.y);
          return { cx, cy, proximity: Math.max(0, 1 - dCursor / 240) };
        });

        ctx.globalCompositeOperation = "source-over";
        ctx.lineWidth = 1;
        for (const [a, b] of AST_EDGES) {
          const p1 = coords[a];
          const p2 = coords[b];
          const edgeGlow = Math.max(p1.proximity, p2.proximity);
          ctx.strokeStyle =
            edgeGlow > 0.08
              ? hexToRgba(activeColor, 0.12 + edgeGlow * 0.25)
              : "rgba(113, 113, 122, 0.14)";
          ctx.beginPath();
          ctx.moveTo(p1.cx, p1.cy);
          ctx.lineTo(p2.cx, p2.cy);
          ctx.stroke();
        }

        for (const pt of coords) {
          ctx.fillStyle =
            pt.proximity > 0.08
              ? hexToRgba(activeColor, 0.35 + pt.proximity * 0.5)
              : "rgba(161, 161, 170, 0.25)";
          ctx.beginPath();
          ctx.arc(pt.cx, pt.cy, 2 + pt.proximity * 2.2, 0, Math.PI * 2);
          ctx.fill();
        }

        // 2. Additive blending for Google-palette ribbon trail & luminous sparks
        ctx.globalCompositeOperation = "lighter";

        if (trail.length > 1) {
          for (let i = 1; i < trail.length; i++) {
            const p0 = trail[i - 1];
            const p1 = trail[i];
            ctx.strokeStyle = hexToRgba(p1.color, p1.alpha * 0.45);
            ctx.lineWidth = 2.5 + p1.alpha * 3.5;
            ctx.lineCap = "round";
            ctx.beginPath();
            ctx.moveTo(p0.x, p0.y);
            ctx.lineTo(p1.x, p1.y);
            ctx.stroke();
          }
        }

        for (let i = trail.length - 1; i >= 0; i--) {
          trail[i].alpha -= 0.025;
          if (trail[i].alpha <= 0) {
            trail.splice(i, 1);
          }
        }

        for (let i = sparks.length - 1; i >= 0; i--) {
          const s = sparks[i];
          s.x += s.vx;
          s.y += s.vy;
          s.vx *= 0.985;
          s.vy *= 0.985;
          s.alpha -= s.decay;
          if (s.alpha <= 0) {
            sparks.splice(i, 1);
            continue;
          }

          const grad = ctx.createRadialGradient(
            s.x,
            s.y,
            0,
            s.x,
            s.y,
            s.size * 2.8
          );
          grad.addColorStop(0, hexToRgba(s.color, Math.min(0.85, s.alpha)));
          grad.addColorStop(0.5, hexToRgba(s.color, s.alpha * 0.35));
          grad.addColorStop(1, "rgba(0, 0, 0, 0)");

          ctx.fillStyle = grad;
          ctx.beginPath();
          ctx.arc(s.x, s.y, s.size * 2.8, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      rafId = requestAnimationFrame(render);
    };

    rafId = requestAnimationFrame(render);

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("mousemove", handleMouseMove);
      window.removeEventListener("click", handleClick);
      window.removeEventListener("resize", resize);
    };
  }, []);

  return (
    <div className="fixed inset-0 -z-10 pointer-events-none overflow-hidden bg-[#09090b]">
      {/* Subtle Engineering Dot-Matrix */}
      <div
        className="absolute inset-0 opacity-30"
        style={{
          backgroundImage:
            "radial-gradient(rgba(161, 161, 170, 0.24) 1px, transparent 1px)",
          backgroundSize: "24px 24px",
        }}
      />

      {/* Ambient Corner Aurora Blobs */}
      <div className="absolute -top-40 -left-24 h-[420px] w-[420px] rounded-full bg-[#4285F4]/10 blur-3xl animate-pulse" />
      <div className="absolute top-1/3 -right-24 h-[380px] w-[380px] rounded-full bg-[#EA4335]/10 blur-3xl animate-pulse" />
      <div className="absolute -bottom-32 left-1/3 h-[380px] w-[380px] rounded-full bg-[#34A853]/10 blur-3xl animate-pulse" />

      {/* Multi-Color Cursor Nebula Spotlight Orbs */}
      {NEBULA_ORBS.map((orb, idx) => (
        <div
          key={idx}
          ref={(el) => {
            orbRefs.current[idx] = el;
          }}
          className="absolute top-0 left-0 rounded-full will-change-transform"
          style={{
            width: orb.radius * 2,
            height: orb.radius * 2,
            background: `radial-gradient(circle, ${orb.color} 0%, transparent 70%)`,
            filter: "blur(28px)",
          }}
        />
      ))}

      {/* Full-Screen Additive Blending Canvas for Ribbon & Sparks */}
      <canvas ref={canvasRef} className="absolute inset-0 w-full h-full" />
    </div>
  );
}
