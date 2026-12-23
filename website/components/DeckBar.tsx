import { Reveal } from "@/components/anim";
import { Btn, Icon } from "@/components/ui";
import { SITE } from "@/lib/content";

export default function DeckBar() {
  return (
    <Reveal>
      <div className="deck" id="deck">
        <span className="deck-icon" aria-hidden>
          <span>PDF</span>
        </span>
        <div className="deck-copy">
          <h2>Sponsorship deck</h2>
          <p>Learn more about the team and partnership opportunities.</p>
        </div>
        <div className="deck-ctas">
          <Btn href={SITE.dossier} download icon="down">
            English
          </Btn>
          <Btn href={SITE.dossierFr} download icon="down" variant="ghost">
            Français
          </Btn>
          <a className="deck-mail" href={`mailto:${SITE.email}?subject=Partnership%20with%20ENP%20Racing%20Team`}>
            or talk to the team <Icon name="arrow" size={14} />
          </a>
        </div>
      </div>
    </Reveal>
  );
}
