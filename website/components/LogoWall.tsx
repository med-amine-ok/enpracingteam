import { Item, Stagger } from "@/components/anim";
import type { Partner } from "@/lib/content";

/** Grid of partner logos (white marks on navy). */
export default function LogoWall({ partners, big }: { partners: Partner[]; big?: boolean }) {
  return (
    <Stagger as="ul" className={`logo-wall ${big ? "logo-wall-big" : ""}`}>
      {partners.map((p) => (
        <Item as="li" key={p.name}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={p.logo} alt={p.name} loading="lazy" decoding="async" />
        </Item>
      ))}
    </Stagger>
  );
}
