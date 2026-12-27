import type { ReactNode } from "react";
import { Avatar } from "@/components/ui/avatar";
import { CarStage } from "@/components/ui/car-stage";
import { LiveryLogo } from "@/components/ui/livery-logo";
import type { Livery } from "@/lib/livery";

type MemberHeroProps = {
  /** Not known yet: a grey shape. */
  member: { id: number; first_name: string; last_name: string } | undefined;
  /** The livery of their department, and the car shown (none: no car). */
  colours: Livery;
  car: string | null;
  /** The title of the page when it is not the member's name ("My profile"): the name then comes second. */
  pageTitle?: string;
  /** Their main membership. */
  membership?: { role: { name: string }; org_unit: { name: string } };
  /** Under the name: badges, dates, a button. */
  children?: ReactNode;
};

/** The top of a member's page: who they are, beside their department's car. */
export function MemberHero({ member, colours, car, pageTitle, membership, children }: MemberHeroProps) {
  const Name = pageTitle ? "h2" : "h1";
  return (
    <CarStage
      livery={{ color: colours.color, shade: colours.shade, car }}
      size="hero"
      className="flex min-h-68 flex-col justify-center gap-4 p-5 sm:p-8"
    >
      {pageTitle ? (
        <h1 className="heading text-lg leading-tight font-bold tracking-wide text-steel">{pageTitle}</h1>
      ) : null}
      {member ? (
        <div className="flex flex-wrap items-start gap-x-6 gap-y-4 md:max-w-[52%]">
          <span className="rounded-full border-3 p-1" style={{ borderColor: colours.color }}>
            <Avatar
              firstName={member.first_name}
              lastName={member.last_name}
              seed={member.id}
              className="size-16 text-xl sm:size-24 sm:text-3xl"
            />
          </span>
          <div className="min-w-0 flex-1 basis-56">
            <Name className="heading text-4xl leading-none font-extrabold break-words sm:text-5xl sm:leading-none rtl:text-3xl rtl:leading-tight">
              <bdi>
                {member.first_name} {member.last_name}
              </bdi>
            </Name>
            {membership ? (
              <p className="mt-3 flex items-center gap-2.5 text-sm font-semibold text-white/90">
                <LiveryLogo livery={colours} className="size-8" />
                <bdi>{`${membership.role.name} · ${membership.org_unit.name}`}</bdi>
              </p>
            ) : null}
            {children}
          </div>
        </div>
      ) : (
        <div className="h-24 w-80 max-w-full animate-pulse rounded bg-white/10" aria-hidden="true" />
      )}
    </CarStage>
  );
}
