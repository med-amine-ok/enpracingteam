"use client";

import { motion, useInView } from "motion/react";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Item, Stagger } from "@/components/anim";
import { Icon } from "@/components/ui";
import { CLUB_DEPARTMENTS, FS_DEPARTMENTS, GOVERNANCE, type Unit } from "@/lib/content";
import { MEMBERS, type Member } from "@/lib/members";

/** Organisation chart. Names come from lib/members.ts (names and roles only, no contact details). */

type Box = { id: string; name: string; blurb: string; roles: string[] };

const SPECIAL: Box[] = [
  { id: "president", ...GOVERNANCE.president },
  { id: "board", ...GOVERNANCE.board },
  { id: "bureau", ...GOVERNANCE.bureau },
  {
    id: "fs",
    name: "Formula Student Team",
    blurb: "The technical core: five departments that design, build and race the car.",
    roles: FS_DEPARTMENTS.map((d) => d.name),
  },
];
const ALL = new Map<string, Box>([...SPECIAL, ...CLUB_DEPARTMENTS, ...FS_DEPARTMENTS].map((u) => [u.id, u]));

const roster = (id: string) => MEMBERS[id] ?? [];
const isLead = (m: Member) => !m.junior && /president|lead|head|manager|chief/i.test(m.role);
/** Roles that only repeat the group's own name add nothing next to a person. */
const GENERIC = new Set(["Board member", "Executive Bureau", "Member", "Junior member"]);

/** What a department box shows: its lead(s), or its size when nobody leads it. */
function headline(id: string) {
  const leads = roster(id).filter(isLead);
  return leads.length ? leads.map((m) => m.name).join(", ") : `${roster(id).length} members`;
}

function People({ title, people }: { title: string; people: Member[] }) {
  if (!people.length) return null;
  return (
    <div>
      <h3 className="drawer-sub">{title}</h3>
      <ul className="drawer-people">
        {people.map((m) => (
          <li key={m.name}>
            <b>{m.name}</b>
            {!GENERIC.has(m.role) && <small>{m.role}</small>}
          </li>
        ))}
      </ul>
    </div>
  );
}

type Line = { key: string; d: string; fs?: boolean };
type Point = { x: number; y: number };
type Chart = { lines: Line[]; dots: Point[]; w: number; h: number };

/** Works out the connecting lines from where the boxes actually sit. Null on narrow screens (stacked list). */
function layout(box: HTMLElement): Chart | null {
  if (innerWidth < 900) return null;
  const b = box.getBoundingClientRect();
  const rect = (id: string) => {
    const r = box.querySelector(`[data-node="${id}"]`)!.getBoundingClientRect();
    const x = r.left - b.left;
    const y = r.top - b.top;
    return { left: x, right: x + r.width, top: y, bottom: y + r.height, cx: x + r.width / 2, cy: y + r.height / 2 };
  };
  const lines: Line[] = [];
  const dots: Point[] = [];

  const president = rect("president");
  const board = rect("board");
  const bureau = rect("bureau");
  lines.push(
    { key: "root", d: `M${rect("root").cx},${rect("root").bottom} V${president.top}` },
    { key: "board", d: `M${president.left},${president.cy} H${board.right}` },
    { key: "bureau", d: `M${president.right},${president.cy} H${bureau.left}` },
  );

  const tree = (from: string, to: string[], fs?: boolean) => {
    const p = rect(from);
    const kids = to.map(rect);
    // departments can wrap onto a second row: only the first row hangs from the line
    const top = Math.min(...kids.map((k) => k.top));
    const row = kids.filter((k) => k.top - top < 4);
    const bus = top - 34;
    const xs = [p.cx, ...row.map((k) => k.cx)];
    lines.push({ key: `${from}-trunk`, d: `M${p.cx},${p.bottom} V${bus}`, fs });
    lines.push({ key: `${from}-bus`, d: `M${Math.min(...xs)},${bus} H${Math.max(...xs)}`, fs });
    row.forEach((k, i) => lines.push({ key: `${from}-${i}`, d: `M${k.cx},${bus} V${k.top}`, fs }));
    dots.push(...xs.map((x) => ({ x, y: bus })));
  };
  tree("president", CLUB_DEPARTMENTS.map((d) => d.id));
  // from the Project Department, when nothing sits between it and the Formula Student team
  const rows = new Set(CLUB_DEPARTMENTS.map((d) => Math.round(rect(d.id).top)));
  if (rows.size === 1) tree("projet", ["fs"], true);
  tree("fs", FS_DEPARTMENTS.map((d) => d.id), true);

  return { lines, dots, w: b.width, h: b.height };
}

function Dept({ u, index, fs, onOpen }: { u: Unit; index: string; fs?: boolean; onOpen: (id: string) => void }) {
  return (
    <Item className="org-cell">
      <button type="button" className={`org-node ${fs ? "is-fs" : ""}`} onClick={() => onOpen(u.id)} aria-haspopup="dialog">
        <span className="org-idx">{index}</span>
        <span className="org-name">{u.short}</span>
        <span className="org-lead">{headline(u.id)}</span>
        <span className="org-plus" aria-hidden>
          <Icon name="plus" size={14} />
        </span>
      </button>
    </Item>
  );
}

export default function Structure() {
  const box = useRef<HTMLDivElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const [chart, setChart] = useState<Chart | null>(null);
  const [sel, setSel] = useState<Box | null>(null);
  const seen = useInView(box, { once: true, amount: 0.15 });

  const measure = useCallback(() => {
    if (box.current) setChart(layout(box.current));
  }, []);

  useLayoutEffect(() => {
    // fires once on observe, then whenever the chart changes size
    const ro = new ResizeObserver(measure);
    if (box.current) ro.observe(box.current);
    return () => ro.disconnect();
  }, [measure]);

  useEffect(() => {
    if (!sel) return;
    dialog.current?.showModal();
    document.documentElement.classList.add("menu-open");
    return () => document.documentElement.classList.remove("menu-open");
  }, [sel]);

  const open = (id: string) => setSel(ALL.get(id) ?? null);
  const gov = (id: "president" | "board" | "bureau", kicker: string) => (
    <button
      type="button"
      data-node={id}
      className={`org-gov ${id === "president" ? "org-president" : ""}`}
      onClick={() => open(id)}
      aria-haspopup="dialog"
    >
      <small>{kicker}</small>
      <b>{GOVERNANCE[id].name}</b>
      <span className="org-who">{id === "president" ? roster(id)[0].name : `${roster(id).length} members`}</span>
    </button>
  );

  return (
    <>
      <div ref={box} className="org">
        {chart && (
          <svg className="org-lines" width={chart.w} height={chart.h} aria-hidden>
            {chart.lines.map((l, i) => (
              <motion.path
                key={l.key}
                d={l.d}
                className={`org-line ${l.fs ? "fs" : ""}`}
                initial={{ pathLength: 0 }}
                animate={{ pathLength: seen ? 1 : 0 }}
                transition={{ duration: 0.7, delay: 0.2 + i * 0.05 }}
              />
            ))}
            {chart.dots.map((d, i) => (
              <circle key={i} cx={d.x} cy={d.y} r={3} className="org-dot" />
            ))}
          </svg>
        )}

        <div className="org-row org-r0">
          <div className="org-root" data-node="root">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/brand/r-mark.png" alt="" />
            <span>
              <b>ENP Racing Team</b>
              <small>Student association · ENP Algiers</small>
            </span>
          </div>
        </div>

        <div className="org-row org-r1">
          {gov("board", "Governance")}
          {gov("president", "Leadership")}
          {gov("bureau", "Management")}
        </div>

        <div className="org-label">
          <span>Association departments</span>
        </div>
        <Stagger className="org-row org-r2">
          {CLUB_DEPARTMENTS.map((u, i) => (
            <div className="org-slot" data-node={u.id} key={u.id}>
              <Dept u={u} index={`1.${i + 1}`} onOpen={open} />
            </div>
          ))}
        </Stagger>

        <div className="org-row org-r3">
          <button type="button" className="org-fs" data-node="fs" onClick={() => open("fs")} aria-haspopup="dialog">
            <span className="org-fs-head">
              <small>Project Department · Main project</small>
              <b>Formula Student Team</b>
            </span>
            <span className="org-fs-lead">
              {roster("fs").map((m) => (
                <span key={m.role}>
                  <small>{m.role}</small>
                  {m.name}
                </span>
              ))}
            </span>
          </button>
        </div>

        <div className="org-label fs">
          <span>Technical departments</span>
        </div>
        <Stagger className="org-row org-r4">
          {FS_DEPARTMENTS.map((u, i) => (
            <div className="org-slot" data-node={u.id} key={u.id}>
              <Dept u={u} index={`2.${i + 1}`} fs onOpen={open} />
            </div>
          ))}
        </Stagger>
      </div>

      <dialog
        ref={dialog}
        className="drawer"
        aria-labelledby="drawer-title"
        onClose={() => setSel(null)}
        onClick={(e) => e.target === e.currentTarget && dialog.current?.close()}
      >
        {sel && (
          <motion.div
            className="drawer-panel"
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
          >
            <button type="button" className="drawer-close" onClick={() => dialog.current?.close()} aria-label="Close">
              <Icon name="close" />
            </button>
            <p className="drawer-kicker">ENP Racing Team · Structure</p>
            <h2 className="drawer-title" id="drawer-title">
              {sel.name}
            </h2>
            <p className="drawer-blurb">{sel.blurb}</p>
            <People title={sel.id === "president" ? "President" : "Leadership"} people={roster(sel.id).filter(isLead)} />
            <People title="Members" people={roster(sel.id).filter((m) => !isLead(m) && !m.junior)} />
            <People title="Junior members" people={roster(sel.id).filter((m) => m.junior)} />
            <div>
              <h3 className="drawer-sub">{sel.id === "fs" ? "Departments" : "Missions"}</h3>
              <ul className="drawer-roles">
                {sel.roles.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </div>
          </motion.div>
        )}
      </dialog>
    </>
  );
}
