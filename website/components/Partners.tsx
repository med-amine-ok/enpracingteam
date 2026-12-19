"use client";

import { useEffect, useRef, useState } from "react";
import { PARTNERS } from "@/lib/content";

type PartnerPack = (typeof PARTNERS.packs)[number];

export default function Partners() {
  const [selectedPack, setSelectedPack] = useState<PartnerPack | null>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (selectedPack && !dialog.open) dialog.showModal();
    if (!selectedPack && dialog.open) dialog.close();
  }, [selectedPack]);

  return (
    <>
      <div className="partner-tiers">
        {PARTNERS.packs.map((pack) => (
          <article
            className={`partner-tier partner-tier-${pack.id}`}
            key={pack.id}
            style={{ ["--accent" as string]: pack.accent }}
          >
            <div className="partner-tier-heading">
              <span className="pack-medal" aria-hidden />
              <span className="pack-count">
                {String(pack.partners.length).padStart(2, "0")} partners
              </span>
            </div>
            <h3>{pack.name}</h3>
            <p>{pack.perks}</p>
            <button
              className="partner-more-button"
              type="button"
              onClick={() => setSelectedPack(pack)}
              aria-haspopup="dialog"
            >
              More <span aria-hidden>→</span>
            </button>
          </article>
        ))}
      </div>

      <dialog
        className="partner-dialog"
        ref={dialogRef}
        aria-labelledby="partner-dialog-title"
        onCancel={() => setSelectedPack(null)}
        onClose={() => setSelectedPack(null)}
        onClick={(event) => {
          if (event.target === event.currentTarget) dialogRef.current?.close();
        }}
      >
        {selectedPack && (
          <div
            className={`partner-dialog-content partner-dialog-${selectedPack.id}`}
            style={{ ["--accent" as string]: selectedPack.accent }}
          >
            <button
              className="partner-dialog-close"
              type="button"
              onClick={() => dialogRef.current?.close()}
              aria-label="Close partner list"
            >
              ×
            </button>
            <small className="partner-dialog-kicker">ENP RACING TEAM · PARTNERS</small>
            <h3 id="partner-dialog-title">{selectedPack.name}</h3>
            <p>{selectedPack.perks}</p>
            <ul className="partner-dialog-logos">
              {selectedPack.partners.map((partner) => (
                <li key={partner.name}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={partner.logo}
                    alt={partner.name}
                    loading="lazy"
                    decoding="async"
                  />
                  <span>{partner.name}</span>
                </li>
              ))}
              {selectedPack.id === "gold" && (
                <li className="partner-dialog-invite">
                  <a href="#deck" onClick={() => dialogRef.current?.close()}>
                    <b>Your logo here</b>
                    <span>Become a partner →</span>
                  </a>
                </li>
              )}
            </ul>
          </div>
        )}
      </dialog>
    </>
  );
}
