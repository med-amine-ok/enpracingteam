import { Boxes, FileText, ListChecks } from "lucide-react";
import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Image from "next/image";
import { Suspense, type CSSProperties } from "react";
import { LogoFull } from "@/components/brand/logo";
import { LanguageSwitcher } from "@/components/language-switcher";
import { LoginForm } from "@/features/auth/login-form";
import { livery } from "@/lib/livery";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Login");
  return { title: t("title") };
}

export default function LoginPage() {
  const t = useTranslations("Login");
  return (
    <main className="grid min-h-dvh bg-canvas lg:grid-cols-[1.25fr_1fr]">
      <BrandPanel />
      <section className="flex flex-col px-6 py-6 sm:px-10">
        <div className="flex items-center justify-between gap-4 lg:justify-end">
          <LogoFull className="w-20 lg:hidden" />
          <LanguageSwitcher />
        </div>
        <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center py-12">
          <Suspense>
            <LoginForm />
          </Suspense>
        </div>
        <p className="text-center text-xs text-muted">{t("footer")}</p>
      </section>
    </main>
  );
}

/** The night-blue panel of the team's Figma (decision D-022): the logo, the motto, what the ERP gathers. */
function BrandPanel() {
  const t = useTranslations("Brand");
  const club = livery("team");
  const features = [
    { icon: ListChecks, text: t("featureProjects") },
    { icon: Boxes, text: t("featureStock") },
    { icon: FileText, text: t("featureDocuments") },
  ];
  return (
    <aside
      className="relative isolate hidden overflow-hidden bg-navy p-12 text-white lg:flex lg:flex-col lg:justify-between lg:gap-10"
      style={{ "--stage-color": club.color, "--stage-shade": club.shade } as CSSProperties}
    >
      {/* The garage of the club, without a car: light, carbon, the circuit. Decoration only. */}
      <span className="car-stage-light absolute inset-0 -z-10" aria-hidden="true" />
      <span className="carbon absolute inset-0 -z-10" aria-hidden="true" />
      <span className="beam absolute inset-0 -z-10" aria-hidden="true" />
      <Image
        src="/racing/circuit-grey.svg"
        alt=""
        width={630}
        height={201}
        loading="eager"
        className="absolute end-6 top-36 -z-10 w-4/6 opacity-50"
      />
      <span className="checker absolute end-0 top-0 -z-10 h-6 w-32 opacity-40" aria-hidden="true" />
      <LogoFull tone="light" className="w-36" />
      <div className="max-w-2xl">
        <p className="mb-3 text-2xs font-semibold tracking-[0.14em] text-steel uppercase">{t("eyebrow")}</p>
        <h2 className="heading mb-5 text-5xl leading-[1.05] font-extrabold whitespace-pre-line xl:text-6xl xl:leading-[1.05] rtl:leading-tight">
          {t("headline")}
        </h2>
        <p className="max-w-md leading-relaxed text-steel">{t("tagline")}</p>
        <ul className="mt-9 space-y-4">
          {features.map(({ icon: Icon, text }) => (
            <li key={text} className="flex items-center gap-4 text-sm">
              <span className="slant grid size-9 shrink-0 place-items-center bg-racing">
                <Icon className="size-4" aria-hidden="true" />
              </span>
              {text}
            </li>
          ))}
        </ul>
      </div>
      <p className="font-display text-sm font-semibold tracking-widest text-steel uppercase">{t("school")}</p>
    </aside>
  );
}
