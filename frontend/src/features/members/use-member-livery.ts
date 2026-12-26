"use client";

import { useMe } from "@/features/auth/use-me";
import { clubToday } from "@/lib/dates";
import { livery, liveryOfMemberships, mainMembership, type Livery } from "@/lib/livery";
import { useOrgUnits } from "./use-members";

type MemberLivery = {
  /** The livery of the member's department. */
  colours: Livery;
  /** The car shown to them: their department's, the Ferrari for the Bureau, the Board and the whole team. */
  car: Livery;
  /** The name of the unit of their main current membership (none: not placed anywhere yet). */
  unit: string | null;
};

/**
 * The livery of the logged-in member. Null until it is certain: the member, then the units tree, which says in
 * which department a team is. Another department's car is so never shown for a moment.
 */
export function useMemberLivery(): MemberLivery | null {
  const { data: member } = useMe();
  const units = useOrgUnits(Boolean(member));
  if (!member || units.isPending) {
    return null;
  }
  // The member is only known in the browser: "today" is never frozen at build time.
  const today = clubToday(new Date());
  const colours = liveryOfMemberships(member.memberships, today, units.data);
  return {
    colours,
    car: colours.car ? colours : livery("projet"),
    unit: mainMembership(member.memberships, today)?.org_unit.name ?? null,
  };
}
