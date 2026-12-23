"use client";

import { useEffect, useRef } from "react";

/** Draws the hero photo (the <img> beside it) through WebGL. Without WebGL the photo itself stays. */
export default function HeroCanvas() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const img = canvas?.parentElement?.querySelector("img");
    if (!canvas || !img || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let stop = () => {};
    let cancelled = false;

    Promise.all([import("@/components/heroScene"), img.decode()])
      .then(([{ startHero }]) => {
        if (!cancelled) stop = startHero(canvas, img);
      })
      .catch(() => {
        /* keep the plain photo */
      });

    return () => {
      cancelled = true;
      stop();
    };
  }, []);

  return <canvas ref={ref} className="hero-canvas" aria-hidden />;
}
