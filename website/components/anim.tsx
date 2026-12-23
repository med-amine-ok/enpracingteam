"use client";

import {
  animate,
  motion,
  MotionConfig,
  useInView,
  useMotionValue,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
  type Variants,
} from "motion/react";
import { useEffect, useRef, type CSSProperties, type PointerEvent, type ReactNode } from "react";

/** Shared Framer Motion building blocks. Pages stay server components and compose these. */

const EASE = [0.16, 1, 0.3, 1] as const;
const VIEW = { once: true, margin: "0px 0px -10% 0px" } as const;

export function MotionProvider({ children }: { children: ReactNode }) {
  return <MotionConfig reducedMotion="user">{children}</MotionConfig>;
}

const TAGS = {
  div: motion.div,
  ul: motion.ul,
  ol: motion.ol,
  li: motion.li,
  article: motion.article,
  p: motion.p,
};
type Tag = keyof typeof TAGS;
type Box = { children: ReactNode; className?: string; style?: CSSProperties; as?: Tag };

const FROM = {
  up: { opacity: 0, y: 48 },
  left: { opacity: 0, x: -64 },
  right: { opacity: 0, x: 64 },
  scale: { opacity: 0, scale: 0.92 },
};

/** Fades/slides in once, when it enters the screen. */
export function Reveal({
  children,
  className,
  style,
  as = "div",
  from = "up",
  delay = 0,
}: Box & { from?: keyof typeof FROM; delay?: number }) {
  const M = TAGS[as] as typeof motion.div;
  return (
    <M
      className={className}
      style={style}
      initial={FROM[from]}
      whileInView={{ opacity: 1, x: 0, y: 0, scale: 1 }}
      viewport={VIEW}
      transition={{ duration: 0.9, ease: EASE, delay }}
    >
      {children}
    </M>
  );
}

const GROUP: Variants = { hidden: {}, show: { transition: { staggerChildren: 0.07 } } };
const ITEM: Variants = {
  hidden: { opacity: 0, y: 36 },
  show: { opacity: 1, y: 0, transition: { duration: 0.8, ease: EASE } },
};

/** Parent of <Item>s: they enter one after another. */
export function Stagger({ children, className, style, as = "div" }: Box) {
  const M = TAGS[as] as typeof motion.div;
  return (
    <M
      className={className}
      style={style}
      variants={GROUP}
      initial="hidden"
      whileInView="show"
      viewport={{ once: true, amount: 0.05 }}
    >
      {children}
    </M>
  );
}

export function Item({ children, className, style, as = "div" }: Box) {
  const M = TAGS[as] as typeof motion.div;
  return (
    <M className={className} style={style} variants={ITEM}>
      {children}
    </M>
  );
}

/** Headline whose lines rise out of a mask. */
export function SplitTitle({
  lines,
  as = "h2",
  className,
  delay = 0,
}: {
  lines: ReactNode[];
  as?: "h1" | "h2";
  className?: string;
  delay?: number;
}) {
  const M = as === "h1" ? motion.h1 : motion.h2;
  return (
    <M
      className={className}
      initial="hidden"
      whileInView="show"
      viewport={{ once: true }}
      variants={{ hidden: {}, show: { transition: { staggerChildren: 0.1, delayChildren: delay } } }}
    >
      {lines.map((line, i) => (
        <span className="line" key={i}>
          <motion.span
            variants={{
              hidden: { y: "115%", rotate: 3 },
              show: { y: 0, rotate: 0, transition: { duration: 1.1, ease: EASE } },
            }}
          >
            {line}
          </motion.span>
        </span>
      ))}
    </M>
  );
}

/** Oversized layer that drifts while its (overflow-hidden) parent crosses the screen. */
export function Parallax({ children, amount = 8 }: { children: ReactNode; amount?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start end", "end start"] });
  const y = useTransform(scrollYProgress, [0, 1], [`${-amount}%`, `${amount}%`]);
  return (
    <motion.div ref={ref} style={{ position: "absolute", inset: `${-amount}% 0`, y }}>
      {children}
    </motion.div>
  );
}

/** Counts up to `value` when seen. The server renders the final number. */
export function Counter({ value }: { value: number }) {
  const ref = useRef<HTMLSpanElement>(null);
  const seen = useInView(ref, { once: true });
  const reduce = useReducedMotion();
  useEffect(() => {
    const el = ref.current;
    if (!seen || reduce || !el) return;
    const run = animate(0, value, {
      duration: 1.4,
      ease: EASE,
      onUpdate: (v) => (el.textContent = String(Math.round(v))),
    });
    return () => {
      run.stop();
      el.textContent = String(value);
    };
  }, [seen, reduce, value]);
  return <span ref={ref}>{value}</span>;
}

/** Plate that leans toward the mouse in 3D. */
export function Tilt({ children, className, max = 7 }: { children: ReactNode; className?: string; max?: number }) {
  const reduce = useReducedMotion();
  const px = useMotionValue(0);
  const py = useMotionValue(0);
  const spring = { stiffness: 180, damping: 18 };
  const rotateX = useSpring(useTransform(py, [-0.5, 0.5], [max, -max]), spring);
  const rotateY = useSpring(useTransform(px, [-0.5, 0.5], [-max, max]), spring);
  const move = (e: PointerEvent<HTMLDivElement>) => {
    if (reduce || e.pointerType !== "mouse") return;
    const r = e.currentTarget.getBoundingClientRect();
    px.set((e.clientX - r.left) / r.width - 0.5);
    py.set((e.clientY - r.top) / r.height - 0.5);
  };
  const reset = () => {
    px.set(0);
    py.set(0);
  };
  return (
    <motion.div
      className={className}
      style={{ rotateX, rotateY, transformPerspective: 900 }}
      onPointerMove={move}
      onPointerLeave={reset}
    >
      {children}
    </motion.div>
  );
}

/** Instrument-cluster dial: the needle sweeps and the arc fills when seen. */
export function Gauge({ k, value, unit, gauge }: { k: string; value: number; unit: string; gauge: number }) {
  return (
    <div className="gauge">
      <div className="gauge-dial">
        <svg viewBox="0 0 200 110" aria-hidden>
          <path className="gauge-track" d="M14 100 A86 86 0 0 1 186 100" />
          <motion.path
            className="gauge-fill"
            d="M14 100 A86 86 0 0 1 186 100"
            initial={{ pathLength: 0 }}
            whileInView={{ pathLength: gauge }}
            viewport={{ once: true }}
            transition={{ duration: 1.4, ease: EASE }}
          />
          {Array.from({ length: 21 }, (_, i) => {
            const a = Math.PI - (i / 20) * Math.PI;
            const r1 = i % 5 === 0 ? 66 : 72;
            const at = (n: number) => n.toFixed(2);
            return (
              <line
                key={i}
                x1={at(100 + Math.cos(a) * r1)}
                y1={at(100 - Math.sin(a) * r1)}
                x2={at(100 + Math.cos(a) * 78)}
                y2={at(100 - Math.sin(a) * 78)}
                className={i % 5 === 0 ? "major" : ""}
              />
            );
          })}
        </svg>
        <motion.span
          className="gauge-needle"
          initial={{ "--a": "-90deg" } as never}
          whileInView={{ "--a": `${-90 + gauge * 180}deg` } as never}
          viewport={{ once: true }}
          transition={{ type: "spring", stiffness: 60, damping: 9 }}
        />
        <span className="gauge-hub" />
      </div>
      <div className="gauge-read">
        <b>
          <Counter value={value} />
        </b>
        <span>{unit}</span>
      </div>
      <div className="gauge-key">{k}</div>
    </div>
  );
}
