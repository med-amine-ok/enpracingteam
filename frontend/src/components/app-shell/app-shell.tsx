"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Bell,
  Bot,
  Boxes,
  Calculator,
  ClipboardList,
  CalendarDays,
  ChevronDown,
  ChevronsLeft,
  ChevronsRight,
  Cpu,
  FileText,
  FolderKanban,
  Gauge,
  HandHeart,
  House,
  Layers,
  LoaderCircle,
  LogOut,
  Menu,
  Network,
  ShieldAlert,
  ShieldCheck,
  ShoppingCart,
  Trophy,
  UserRound,
  Users,
  Wallet,
  Wrench,
  X,
  type LucideIcon,
} from "lucide-react";
import { useTranslations } from "next-intl";
import Image from "next/image";
import { Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import { Logo, LogoMark } from "@/components/brand/logo";
import { LanguageSwitcher } from "@/components/language-switcher";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { logout, type Me } from "@/features/auth/api";
import { meQueryKey, useMe } from "@/features/auth/use-me";
import { useMemberLivery } from "@/features/members/use-member-livery";
import { NotificationBell } from "@/features/notifications/notification-bell";
import { useUnreadCount } from "@/features/notifications/queries";
import { useReportingRights } from "@/features/team/queries";
import { useWorkMe } from "@/features/workflow/queries";
import { WorkFinder } from "@/features/workflow/work-finder";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { pageWithoutLocale } from "@/i18n/routing";
import { errorText } from "@/lib/error-text";
import { SECTION_LIVERIES, livery } from "@/lib/livery";
import { cn } from "@/lib/utils";
import { MemberAvatar } from "./member-avatar";

type NavKey =
  | "home"
  | "profile"
  | "directory"
  | "orgChart"
  | "roles"
  | "projects"
  | "subsystems"
  | "bom"
  | "purchasing"
  | "stock"
  | "finance"
  | "meetings"
  | "documents"
  | "workshop"
  | "ranking"
  | "discipline"
  | "engagement"
  | "assistant"
  | "team"
  | "work"
  | "scoring"
  | "notifications";

type NavItem = {
  key: NavKey;
  icon: LucideIcon;
  href: string;
  needs?: "dashboard" | "scoring" | "roles" | "ranking" | "finance";
};

/**
 * The menu, in the groups of the team's Figma (decision D-022). `needs`: shown only to who may see it (the Team
 * Manager's dashboard: the bureau and the leaders; the scoring workspace: its admins only, absent for anybody else,
 * documentation/documentation_Tasks front guide §2.1).
 */
const NAVIGATION: { group: "main" | "team" | "execution" | "logistics"; items: NavItem[] }[] = [
  {
    group: "main",
    items: [
      { key: "home", icon: House, href: "/" },
      { key: "profile", icon: UserRound, href: "/profile" },
      { key: "notifications", icon: Bell, href: "/notifications" },
    ],
  },
  {
    group: "team",
    items: [
      { key: "directory", icon: Users, href: "/directory" },
      { key: "orgChart", icon: Network, href: "/org-chart" },
      { key: "roles", icon: ShieldCheck, href: "/admin/roles", needs: "roles" },
      { key: "team", icon: Gauge, href: "/team", needs: "dashboard" },
      { key: "ranking", icon: Trophy, href: "/ranking", needs: "ranking" },
      { key: "scoring", icon: Calculator, href: "/scoring", needs: "scoring" },
      { key: "engagement", icon: HandHeart, href: "/engagement" },
      { key: "discipline", icon: ShieldAlert, href: "/discipline" },
    ],
  },
  {
    group: "execution",
    items: [
      { key: "projects", icon: FolderKanban, href: "/projects" },
      { key: "subsystems", icon: Cpu, href: "/subsystems" },
      { key: "bom", icon: Layers, href: "/bom" },
      { key: "work", icon: ClipboardList, href: "/work" },
      { key: "meetings", icon: CalendarDays, href: "/meetings" },
      { key: "documents", icon: FileText, href: "/documents" },
      { key: "assistant", icon: Bot, href: "/assistant" },
    ],
  },
  {
    group: "logistics",
    items: [
      { key: "workshop", icon: Wrench, href: "/workshop" },
      { key: "purchasing", icon: ShoppingCart, href: "/purchasing" },
      { key: "stock", icon: Boxes, href: "/stock" },
      { key: "finance", icon: Wallet, href: "/finance", needs: "finance" },
    ],
  },
];

const ALL_ITEMS = NAVIGATION.flatMap(({ items }) => items);

/**
 * Frame of the pages of logged-in members: side navigation, top bar, and the session check.
 * The frame and the page are always drawn (Next.js prerenders them, so navigation is instant);
 * what depends on the member shows a placeholder until the API has answered, in the browser.
 */
export function AppShell({ children }: { children: ReactNode }) {
  const t = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const me = useMe();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [menuOpen, setMenuOpen] = useState(false);
  // The side menu reduced to its icons (large screens), as the Figma's.
  const [collapsed, setCollapsed] = useState(false);

  const signOut = useMutation({
    mutationFn: logout,
    onSuccess: () => {
      // Nothing of this member's (data, rights) is kept for whoever logs in next on this browser.
      queryClient.clear();
      queryClient.setQueryData(meQueryKey, null);
      router.replace("/login");
    },
  });

  // No valid session (expired, or logged out on another device): back to the login page, which
  // then reopens this page with its parameters.
  useEffect(() => {
    if (me.data === null && !signOut.isSuccess) {
      const page = pageWithoutLocale(window.location);
      router.replace(page === "/" ? "/login" : { pathname: "/login", query: { next: page } });
    }
  }, [me.data, signOut.isSuccess, router]);

  useEffect(() => {
    if (!menuOpen) {
      return;
    }
    const closeOnEscape = (event: KeyboardEvent) => event.key === "Escape" && setMenuOpen(false);
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [menuOpen]);

  const member = me.data ?? null;
  const memberColour = useMemberLivery()?.colours.color;
  const sidebar = (reduced: boolean) => (
    <Sidebar
      member={member}
      collapsed={reduced}
      onToggle={() => setCollapsed((value) => !value)}
      onNavigate={() => setMenuOpen(false)}
      onLogout={() => signOut.mutate()}
      loggingOut={signOut.isPending || signOut.isSuccess}
      logoutError={signOut.isError ? errorText(signOut.error, tErrors) : null}
    />
  );

  return (
    <div
      className={cn(
        // On paper (a printed report), only the page: no menu, no top bar, the whole width.
        "min-h-dvh lg:grid print:block",
        collapsed ? "lg:grid-cols-[4.5rem_minmax(0,1fr)]" : "lg:grid-cols-[14.5rem_minmax(0,1fr)]",
      )}
    >
      <div className="print-hidden sticky top-0 hidden h-dvh lg:block">{sidebar(collapsed)}</div>
      {menuOpen ? (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            aria-label={t("closeMenu")}
            className="absolute inset-0 bg-navy/50 backdrop-blur-[2px]"
            onClick={() => setMenuOpen(false)}
          />
          <div className="absolute inset-y-0 start-0 w-72 max-w-[85vw] shadow-2xl">{sidebar(false)}</div>
        </div>
      ) : null}
      {/* One stacking context for the bar and the page: the windows of a page open above the bar. */}
      <div className="isolate flex min-w-0 flex-col">
        <header className="print-hidden sticky top-0 z-30 flex h-15 items-center gap-3 border-b border-line bg-surface/95 px-4 backdrop-blur-md sm:px-7">
          <button
            type="button"
            className="-ms-1.5 grid size-9 shrink-0 place-items-center rounded-lg text-ink hover:bg-canvas lg:hidden pointer-coarse:size-11"
            aria-label={menuOpen ? t("closeMenu") : t("openMenu")}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? <X className="size-5" aria-hidden="true" /> : <Menu className="size-5" aria-hidden="true" />}
          </button>
          <p className="flex min-w-0 items-center gap-2 truncate text-sm">
            <span className="hidden text-muted sm:inline">ENP Racing</span>
            <span className="hidden text-line sm:inline" aria-hidden="true">
              /
            </span>
            <Suspense
              fallback={
                <span className="inline-block h-3 w-20 animate-pulse rounded bg-line align-middle" aria-hidden="true" />
              }
            >
              <CurrentSectionName />
            </Suspense>
          </p>
          <div className="ms-auto flex items-center gap-3 sm:gap-4">
            {member ? <WorkFinder /> : null}
            <Suspense fallback={null}>
              <SectionCar />
            </Suspense>
            <LanguageSwitcher />
            <NotificationBell enabled={member !== null} />
            {member ? (
              <MemberAvatar member={member} color={memberColour} />
            ) : (
              <span className="size-8 animate-pulse rounded-full bg-line" aria-hidden="true" />
            )}
          </div>
          <Suspense fallback={null}>
            <SectionLine />
          </Suspense>
        </header>
        <main className="racing-canvas flex-1 px-4 py-6 sm:px-7 lg:pb-10 print:p-0">
          {me.isError ? (
            <div className="mx-auto max-w-md space-y-4">
              <Alert tone="error">{errorText(me.error, tErrors)}</Alert>
              <Button variant="secondary" onClick={() => me.refetch()}>
                {t("retry")}
              </Button>
            </div>
          ) : (
            children
          )}
        </main>
      </div>
    </div>
  );
}

/**
 * The section of the page shown, from its address ("home" when none matches). Next.js only knows
 * the address of pages such as /projects/12 when they are requested: the components that read it
 * are wrapped in <Suspense>, so the rest of the frame is still prerendered and shows at once.
 */
function useCurrentSection(): NavKey {
  const pathname = usePathname();
  // Pages reached without being in the menu: a member's sheet belongs to the directory.
  const page = pathname.startsWith("/members/") ? "/directory" : pathname;
  const me = useMe();
  const work = useWorkMe();
  const key =
    ALL_ITEMS.find(({ href }) => href !== "/" && (page === href || page.startsWith(href + "/")))?.key ?? "home";
  // Option B Strict Confidentiality: never reveal ranking, scoring, or ranking-data in breadcrumbs/title.
  if (key === "scoring" && !work.data?.scoring) {
    return "home";
  }
  if (key === "ranking" && !me.data?.capabilities?.ranking?.can_access_monthly) {
    return "home";
  }
  if (
    (page === "/work/ranking-data" || page.startsWith("/work/ranking-data/")) &&
    !me.data?.capabilities?.ranking?.can_manage_quality_inputs
  ) {
    return "home";
  }
  return key;
}

function CurrentSectionName() {
  const t = useTranslations("Shell");
  const section = useCurrentSection();
  return (
    <span className="heading truncate pe-1 text-lg leading-tight font-bold tracking-wide text-navy">{t(section)}</span>
  );
}

/**
 * What the top bar wears: on the home page the member's own car, elsewhere the section's livery, as in the Figma.
 * Null while the member's is not known.
 */
function useTopBarLivery() {
  const section = useCurrentSection();
  const mine = useMemberLivery();
  return section === "home" ? (mine?.car ?? null) : livery(SECTION_LIVERIES[section] ?? "projet");
}

/** The car of the top bar (wide screens). */
function SectionCar() {
  const colours = useTopBarLivery();
  if (!colours?.car) {
    // The same place, so that the search field does not move when the car comes.
    return <span className="hidden w-34 xl:block" aria-hidden="true" />;
  }
  return (
    <span className="hidden shrink-0 items-center gap-2.5 xl:flex" aria-hidden="true">
      <span className="text-2xs font-semibold tracking-widest text-muted uppercase">{colours.team}</span>
      <Image
        src={colours.car}
        alt=""
        width={1018}
        height={224}
        loading="eager"
        className="h-auto w-34 drop-shadow-[0_5px_3px_rgb(17_32_44/0.32)]"
      />
    </span>
  );
}

/** A line in the same livery under the top bar. */
function SectionLine() {
  const colours = useTopBarLivery();
  if (!colours) {
    return null;
  }
  return (
    <span
      className="pointer-events-none absolute inset-x-0 -bottom-px h-[3px] rtl:-scale-x-100"
      style={{ background: "linear-gradient(90deg, " + colours.color + ", transparent 65%)" }}
      aria-hidden="true"
    />
  );
}

type SidebarProps = {
  /** null while the API has not answered yet. */
  member: Me | null;
  collapsed: boolean;
  onToggle: () => void;
  onNavigate: () => void;
  onLogout: () => void;
  loggingOut: boolean;
  logoutError: string | null;
};

function Sidebar({ member, collapsed, onToggle, onNavigate, onLogout, loggingOut, logoutError }: SidebarProps) {
  const t = useTranslations("Shell");
  const role = member ? currentRole(member) : null;
  const colour = useMemberLivery()?.colours.color;
  return (
    <nav
      aria-label={t("navigation")}
      className="sidebar-scroll relative isolate flex h-full flex-col overflow-hidden bg-linear-to-b from-navy to-navy-950 text-steel [&_:focus-visible]:-outline-offset-2 [&_:focus-visible]:outline-white"
    >
      <span className="carbon absolute inset-0 -z-10" aria-hidden="true" />
      <div
        className={cn(
          "flex shrink-0 items-center border-b border-white/10",
          collapsed ? "flex-col gap-2 px-2 py-3" : "h-15 justify-between gap-2 px-4",
        )}
      >
        <Link
          href="/"
          onClick={onNavigate}
          className="min-w-0 rounded-md"
          aria-label={collapsed ? t("home") : undefined}
        >
          {collapsed ? <LogoMark className="w-9" /> : <Logo tone="light" />}
        </Link>
        <button
          type="button"
          onClick={onToggle}
          className="hidden size-8 shrink-0 place-items-center rounded-md text-steel-dim hover:bg-white/5 hover:text-white lg:grid"
          aria-label={collapsed ? t("expandMenu") : t("collapseMenu")}
          title={collapsed ? t("expandMenu") : t("collapseMenu")}
        >
          {collapsed ? (
            <ChevronsRight className="size-4 rtl:rotate-180" aria-hidden="true" />
          ) : (
            <ChevronsLeft className="size-4 rtl:rotate-180" aria-hidden="true" />
          )}
        </button>
      </div>
      <Suspense fallback={<NavigationLinks current={null} collapsed={collapsed} onNavigate={onNavigate} />}>
        <CurrentNavigationLinks collapsed={collapsed} onNavigate={onNavigate} />
      </Suspense>
      <div className="relative shrink-0 border-t border-white/10 bg-black/20">
        {logoutError ? (
          <p role="alert" className="px-4 pt-3 text-xs text-white">
            {logoutError}
          </p>
        ) : null}
        <div className={cn("flex items-center gap-3 py-3", collapsed ? "flex-col px-2" : "ps-4 pe-2.5")}>
          {member ? (
            <>
              <MemberAvatar member={member} color={colour} onDark />
              {collapsed ? null : (
                <span className="min-w-0 flex-1 leading-tight">
                  <span className="block truncate font-display text-sm font-bold tracking-wide text-white uppercase">
                    {member.first_name} {member.last_name}
                  </span>
                  <span className="mt-0.5 block truncate text-xs text-steel-dim">
                    {role ? <bdi>{role}</bdi> : <bdi dir="ltr">{member.email}</bdi>}
                  </span>
                </span>
              )}
            </>
          ) : (
            <>
              <span className="size-8 shrink-0 animate-pulse rounded-full bg-white/10" aria-hidden="true" />
              {collapsed ? null : <span className="h-3 flex-1 animate-pulse rounded bg-white/10" aria-hidden="true" />}
            </>
          )}
          <button
            type="button"
            onClick={onLogout}
            disabled={loggingOut || !member}
            aria-label={t("logout")}
            title={t("logout")}
            className="grid size-9 shrink-0 place-items-center rounded-md transition-colors hover:bg-white/10 hover:text-white disabled:opacity-60 pointer-coarse:size-11"
          >
            {loggingOut ? (
              <LoaderCircle className="size-[18px] animate-spin" aria-hidden="true" />
            ) : (
              <LogOut className="size-[18px] rtl:rotate-180" aria-hidden="true" />
            )}
          </button>
        </div>
      </div>
    </nav>
  );
}

/** The role of the member's main current membership, shown under their name. */
function currentRole(member: Me) {
  const current = member.memberships.filter((membership) => membership.end_date === null);
  return (current.find((membership) => membership.is_primary) ?? current[0])?.role.name ?? null;
}

function CurrentNavigationLinks({ collapsed, onNavigate }: { collapsed: boolean; onNavigate: () => void }) {
  const current = useCurrentSection();
  return <NavigationLinks current={current} collapsed={collapsed} onNavigate={onNavigate} />;
}

/** `current`: null while the address is not known yet (see useCurrentSection). */
function NavigationLinks({
  current,
  collapsed,
  onNavigate,
}: {
  current: NavKey | null;
  collapsed: boolean;
  onNavigate: () => void;
}) {
  const t = useTranslations("Shell");
  // Only once the member is known: logged out (or just after logging out), the request would only get a 401
  // and try to renew a session that no longer exists.
  const me = useMe();
  const rights = useReportingRights(Boolean(me.data));
  const work = useWorkMe();
  const unread = useUnreadCount(Boolean(me.data)).data ?? 0;
  const allowed = (needs: NavItem["needs"]) => {
    if (!needs) {
      return true;
    }
    if (needs === "scoring") {
      return Boolean(work.data?.scoring);
    }
    if (needs === "ranking") {
      return Boolean(me.data?.capabilities?.ranking?.can_access_monthly);
    }
    if (needs === "finance") {
      return Boolean(me.data?.capabilities?.can_access_finance);
    }
    if (needs === "roles") {
      return Boolean(me.data?.capabilities?.can_manage_roles);
    }
    return Boolean(rights.data?.[needs]);
  };
  const scoringHref = work.data?.scoring?.admin
    ? "/scoring"
    : work.data?.scoring?.publish
      ? "/scoring/runs"
      : "/scoring/formulas";
  const groups = NAVIGATION.map(({ group, items }) => ({ group, shown: items.filter(({ needs }) => allowed(needs)) }));
  const entries = groups.reduce((sum, { shown }) => sum + shown.length, 0);

  const list = useRef<HTMLDivElement>(null);
  const end = useRef<HTMLSpanElement>(null);
  const [more, setMore] = useState(false);
  // The entry of the page shown is always in view, also once the entries that depend on the member are there.
  useEffect(() => {
    list.current?.querySelector("[aria-current]")?.scrollIntoView?.({ block: "nearest" });
  }, [current, entries]);
  // Says when entries are left below the fold.
  useEffect(() => {
    if (!end.current || typeof IntersectionObserver === "undefined") {
      return;
    }
    const observer = new IntersectionObserver(([entry]) => setMore(!entry.isIntersecting), { root: list.current });
    observer.observe(end.current);
    return () => observer.disconnect();
  }, []);

  return (
    <div className="relative flex min-h-0 flex-1 flex-col">
      {/* The list scrolls when the window is short: the account and "log out" stay in view below it. */}
      <div ref={list} className="relative min-h-0 flex-1 overflow-x-hidden overflow-y-auto px-2.5 py-2">
        {groups.map(({ group, shown }) => {
          return (
            <div key={group}>
              {group !== "main" && !collapsed ? (
                <p className="px-2.5 pt-2.5 pb-1 text-2xs font-bold tracking-[0.14em] text-steel-dim uppercase">
                  {t(`groups.${group}`)}
                </p>
              ) : null}
              {group !== "main" && collapsed ? (
                <span className="mx-2 my-1.5 block h-px bg-white/10" aria-hidden="true" />
              ) : null}
              <ul>
                {shown.map(({ key, icon: Icon, href }) => {
                  const active = key === current;
                  const target = key === "scoring" ? scoringHref : href;
                  return (
                    <li key={key}>
                      <Link
                        href={target}
                        onClick={onNavigate}
                        aria-current={active ? "page" : undefined}
                        aria-label={collapsed ? t(key) : undefined}
                        title={collapsed ? t(key) : undefined}
                        className={cn(
                          // Close together with a mouse; a finger's width on a phone or a touch screen.
                          "relative isolate flex min-h-11 scroll-my-10 items-center gap-3 rounded transition-colors lg:min-h-[30px] lg:pointer-coarse:min-h-11",
                          collapsed ? "justify-center lg:min-h-9" : "px-2.5",
                          active ? "text-white" : "hover:bg-white/5 hover:text-white",
                        )}
                      >
                        {active ? (
                          <span className="menu-current absolute inset-0 -z-10 rounded" aria-hidden="true" />
                        ) : null}
                        <Icon
                          className={cn("size-[17px] shrink-0", active ? "text-white" : "text-steel-dim")}
                          aria-hidden="true"
                        />
                        {collapsed ? null : (
                          <span className="flex-1 truncate font-display text-[0.9375rem] leading-tight font-semibold tracking-wider uppercase">
                            {t(key)}
                          </span>
                        )}
                        {key === "notifications" && unread > 0 ? (
                          // The bell of the top bar says the number out loud: not twice.
                          <span
                            className={cn(
                              "grid h-[18px] min-w-[18px] place-items-center rounded-full bg-racing px-1 text-2xs font-bold text-white",
                              active && "ring-1 ring-white/70",
                              collapsed && "absolute end-1 top-0",
                            )}
                            aria-hidden="true"
                          >
                            {unread > 9 ? "9+" : unread}
                          </span>
                        ) : null}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
        <span ref={end} className="block h-px" aria-hidden="true" />
      </div>
      {more ? (
        <span
          className="pointer-events-none absolute inset-x-0 bottom-0 flex h-12 items-end justify-end bg-linear-to-t from-navy-950 to-transparent px-4 pb-2 text-white"
          aria-hidden="true"
        >
          <ChevronDown className="size-4" />
        </span>
      ) : null}
    </div>
  );
}
