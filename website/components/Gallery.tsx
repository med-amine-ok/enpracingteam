"use client";

import { AnimatePresence, motion } from "motion/react";
import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { GALLERY } from "@/lib/content";
import { Item, Stagger } from "@/components/anim";
import { Icon } from "@/components/ui";

/** Photo mosaic with a lightbox. A native modal dialog handles focus, Escape and the page behind. */
export default function Gallery() {
  const [index, setIndex] = useState<number | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const isOpen = index !== null;
  const go = (d: number) => setIndex((i) => (i === null ? i : (i + d + GALLERY.length) % GALLERY.length));

  useEffect(() => {
    if (!isOpen) return;
    dialog.current?.showModal();
    document.documentElement.classList.add("menu-open");
    return () => document.documentElement.classList.remove("menu-open");
  }, [isOpen]);

  const photo = isOpen ? GALLERY[index] : null;

  return (
    <>
      <Stagger className="mosaic">
        {GALLERY.map((g, i) => (
          <Item key={g.src} className={`tile tile-${g.span ?? "n"}`}>
            <button type="button" onClick={() => setIndex(i)} aria-label={`Open photo: ${g.caption}`}>
              <Image src={g.src} alt="" fill sizes="(max-width: 800px) 100vw, 40vw" style={{ objectFit: "cover" }} />
              <span className="tile-cap">
                <b>{String(i + 1).padStart(2, "0")}</b>
                {g.caption}
              </span>
            </button>
          </Item>
        ))}
      </Stagger>

      <dialog
        ref={dialog}
        className="lightbox"
        aria-label="Photo viewer"
        onClose={() => setIndex(null)}
        onClick={(e) => e.target === e.currentTarget && dialog.current?.close()}
        onKeyDown={(e) => {
          if (e.key === "ArrowRight") go(1);
          if (e.key === "ArrowLeft") go(-1);
        }}
      >
        {photo && (
          <>
            <AnimatePresence mode="wait" initial={false}>
              <motion.figure
                key={photo.src}
                className="lightbox-fig"
                initial={{ opacity: 0, scale: 0.97 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.22 }}
              >
                <Image src={photo.src} alt={photo.caption} fill sizes="90vw" style={{ objectFit: "contain" }} />
                <figcaption>
                  <span className="sec-code">
                    {String(index! + 1).padStart(2, "0")}/{GALLERY.length}
                  </span>
                  {photo.caption}
                </figcaption>
              </motion.figure>
            </AnimatePresence>
            <button type="button" className="lb-btn lb-close" onClick={() => dialog.current?.close()} aria-label="Close">
              <Icon name="close" />
            </button>
            <button type="button" className="lb-btn lb-prev" onClick={() => go(-1)} aria-label="Previous photo">
              <Icon name="arrow" />
            </button>
            <button type="button" className="lb-btn lb-next" onClick={() => go(1)} aria-label="Next photo">
              <Icon name="arrow" />
            </button>
          </>
        )}
      </dialog>
    </>
  );
}
