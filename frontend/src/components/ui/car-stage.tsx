import Image from "next/image";
import type { CSSProperties, ReactNode } from "react";
import type { Livery } from "@/lib/livery";
import { cn } from "@/lib/utils";

type CarStageProps = {
  livery: Pick<Livery, "color" | "shade" | "car">;
  /** "hero": the top of a page, with the reflection of the car. "card": a small one, in a list. */
  size?: "hero" | "card";
  className?: string;
  /** Another place or width for a small car (a narrow tile on a phone). */
  carClassName?: string;
  /** Written in white over the dark side, away from the car. */
  children?: ReactNode;
};

/**
 * A department's car in its garage: night blue and carbon, lit in the department's colour, with a shadow on the
 * ground. The picture itself is never changed, nor turned round in Arabic (its sponsors would read backwards).
 * Decoration only: the department is always written beside it.
 */
export function CarStage({ livery, size = "card", className, carClassName, children }: CarStageProps) {
  const hero = size === "hero";
  return (
    <div
      className={cn(
        "relative isolate overflow-hidden bg-navy text-white",
        hero && "rounded-lg shadow-card-hover",
        className,
      )}
      style={{ "--stage-color": livery.color, "--stage-shade": livery.shade } as CSSProperties}
    >
      <span className="car-stage-light absolute inset-0 -z-10" aria-hidden="true" />
      <span className="carbon absolute inset-0 -z-10" aria-hidden="true" />
      {hero ? (
        <span className="pointer-events-none absolute inset-0 -z-10" aria-hidden="true">
          <span className="beam absolute inset-0" />
          <span className="absolute end-24 -top-4 h-8 w-1/2 rounded-[50%] bg-white/50 blur-2xl" />
          <Image
            src="/racing/circuit-grey.svg"
            alt=""
            width={630}
            height={201}
            className="absolute end-4 top-3 hidden w-1/2 opacity-60 md:block"
          />
          <span className="absolute inset-x-0 bottom-0 h-16 border-t border-white/10 bg-linear-to-b from-white/10 to-black/30" />
          <span className="checker absolute end-0 top-0 h-3 w-24 opacity-50" />
        </span>
      ) : (
        <span className="absolute inset-x-0 bottom-0 h-[3px]" style={{ background: livery.color }} aria-hidden="true" />
      )}
      {livery.car ? (
        <span
          className={cn(
            "pointer-events-none absolute -z-10",
            hero
              ? "car-arrives end-6 bottom-8 hidden w-[46%] max-w-[640px] md:block"
              : "end-2.5 bottom-3.5 w-[62%] transition-transform duration-500 group-hover:translate-x-1",
            carClassName,
          )}
          aria-hidden="true"
        >
          <span
            className={cn(
              "absolute inset-x-[2%] rounded-[50%] bg-black/85",
              hero ? "-bottom-2 h-5 blur-[9px]" : "-bottom-1.5 h-3 blur-[5px]",
            )}
          />
          {hero ? (
            <Image
              src={livery.car}
              alt=""
              width={1018}
              height={224}
              className="car-mirror absolute inset-x-0 top-[calc(100%-3px)] w-full opacity-30 blur-[1.5px]"
            />
          ) : null}
          <Image
            src={livery.car}
            alt=""
            width={1018}
            height={224}
            loading={hero ? "eager" : "lazy"}
            className="relative w-full"
          />
        </span>
      ) : null}
      {children}
    </div>
  );
}
