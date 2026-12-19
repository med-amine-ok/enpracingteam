"use client";

import { lazy, Suspense, useEffect, useRef, useState } from "react";

const ScrollScene = lazy(() => import("@/components/ScrollScene"));

export default function PrototypeBonus() {
  const sectionRef = useRef<HTMLElement>(null);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    const section = sectionRef.current;
    if (!section) return;

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setLoaded(true);
          observer.disconnect();
        }
      },
      { rootMargin: "200px" },
    );
    observer.observe(section);
    return () => observer.disconnect();
  }, []);

  return (
    <section
      ref={sectionRef}
      className="prototype-bonus"
      aria-label="ENP Racing Team car animation"
    >
      {loaded && (
        <div id="prototype-stage">
          <Suspense
            fallback={null}
          >
            <ScrollScene />
          </Suspense>
        </div>
      )}
    </section>
  );
}
