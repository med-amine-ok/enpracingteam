"use client";

import { useEffect, useRef, useState } from "react";
import {
  CLUB_DEPARTMENTS,
  FS_DEPARTMENTS,
  CONTACT_PEOPLE,
  type Unit,
} from "@/lib/content";
import { MEMBERS, type Member } from "@/lib/members";

const isLeader = (member: Member) =>
  /\b(head|lead|manager|chief engineer)\b/i.test(member.role);

function normalizeName(name: string) {
  return name.toLowerCase().split(/\s+/).sort().join(" ");
}

function initials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();
}

function DepartmentCard({
  unit,
  index,
  group,
  onSelect,
}: {
  unit: Unit;
  index: number;
  group: "club" | "fs";
  onSelect: (member: Member, department: string) => void;
}) {
  const roster = MEMBERS[unit.id] ?? [];
  const leaders = roster.filter(isLeader);
  const members = roster.filter((member) => !isLeader(member));

  return (
    <article className={`team-card team-card-${group}`}>
      <div className="team-card-top">
        <span className="team-card-index">
          {group === "club" ? "ENP" : "FS"} · {String(index + 1).padStart(2, "0")}
        </span>
        <span className="team-card-count">{roster.length} people</span>
      </div>
      <h4>{unit.name}</h4>
      <p className="team-card-blurb">{unit.blurb}</p>

      <div className="team-card-leads">
        {leaders.length ? (
          leaders.map((leader) => (
            <button
              className="team-person profile-trigger"
              type="button"
              key={`${leader.name}-${leader.role}`}
              onClick={() => onSelect(leader, unit.name)}
              aria-haspopup="dialog"
            >
              <span className="team-avatar" aria-hidden>
                {initials(leader.name)}
              </span>
              <span className="team-person-copy">
                <small>{leader.role}</small>
                <b>{leader.name}</b>
              </span>
            </button>
          ))
        ) : (
          <p className="team-lead-unassigned">Department lead not assigned</p>
        )}
      </div>

      {members.length > 0 && (
        <details className="team-roster">
          <summary className="team-roster-toggle">
            <span>View team members</span>
            <span className="team-roster-count">{members.length}</span>
            <span className="team-roster-icon" aria-hidden />
          </summary>
          <ul className="team-roster-list">
            {members.map((member) => (
              <li key={`${member.name}-${member.role}`}>
                <button
                  className="team-roster-person profile-trigger"
                  type="button"
                  onClick={() => onSelect(member, unit.name)}
                  aria-haspopup="dialog"
                >
                  <b>{member.name}</b>
                  <small>{member.role}</small>
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}
    </article>
  );
}

export default function Structure() {
  const [selectedProfile, setSelectedProfile] = useState<{
    member: Member;
    department: string;
  } | null>(null);
  const profileDialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = profileDialogRef.current;
    if (!dialog) return;

    if (!selectedProfile) {
      if (dialog.open) dialog.close();
      return;
    }

    if (!dialog.open) dialog.showModal();
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        if (dialog.open) dialog.close();
      }
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [selectedProfile]);

  const publicContact = selectedProfile
    ? CONTACT_PEOPLE.find(
        (person) =>
          normalizeName(person.name) === normalizeName(selectedProfile.member.name),
      )
    : undefined;

  return (
    <>
      <div className="team-directory">
        <section className="team-group" aria-labelledby="association-departments">
          <div className="team-group-heading">
            <div>
              <span className="team-group-kicker">ENP RACING TEAM</span>
              <h3 id="association-departments">Association departments</h3>
            </div>
            <span className="team-group-count">06 departments</span>
          </div>
          <div className="team-card-grid">
            {CLUB_DEPARTMENTS.map((unit, index) => (
              <DepartmentCard
                key={unit.id}
                unit={unit}
                index={index}
                group="club"
                onSelect={(member, department) =>
                  setSelectedProfile({ member, department })
                }
              />
            ))}
          </div>
        </section>

        <section className="team-group" aria-labelledby="formula-student-team">
          <div className="team-group-heading">
            <div>
              <span className="team-group-kicker">MAIN PROJECT</span>
              <h3 id="formula-student-team">Formula Student</h3>
            </div>
            <span className="team-group-count">05 departments</span>
          </div>

          <div className="team-leadership" aria-label="Formula Student leadership">
            {MEMBERS.fs.map((leader, index) => (
              <button
                className="team-leadership-person profile-trigger"
                type="button"
                key={`${leader.name}-${leader.role}`}
                onClick={() =>
                  setSelectedProfile({ member: leader, department: "Formula Student" })
                }
                aria-haspopup="dialog"
              >
                <span>{String(index + 1).padStart(2, "0")}</span>
                <small>{leader.role}</small>
                <b>{leader.name}</b>
              </button>
            ))}
          </div>

          <h4 className="team-subheading">Technical departments</h4>
          <div className="team-card-grid">
            {FS_DEPARTMENTS.map((unit, index) => (
              <DepartmentCard
                key={unit.id}
                unit={unit}
                index={index}
                group="fs"
                onSelect={(member, department) =>
                  setSelectedProfile({ member, department })
                }
              />
            ))}
          </div>
        </section>
      </div>

      <dialog
        className="member-profile-dialog"
        ref={profileDialogRef}
        aria-labelledby="member-profile-name"
        onCancel={() => setSelectedProfile(null)}
        onClose={() => setSelectedProfile(null)}
        onClick={(event) => {
          if (event.target === event.currentTarget) profileDialogRef.current?.close();
        }}
      >
        {selectedProfile && (
          <div className="member-profile-card">
            <button
              className="member-profile-close"
              type="button"
              onClick={() => profileDialogRef.current?.close()}
              aria-label="Close member profile"
            >
              ×
            </button>
            <div
              className="member-profile-visual"
              role="img"
              aria-label={`Portrait of ${selectedProfile.member.name} not provided`}
            >
              <span className="member-profile-avatar" aria-hidden>
                {initials(selectedProfile.member.name)}
              </span>
              <small>Portrait not provided</small>
            </div>
            <div className="member-profile-info">
              <div className="member-profile-heading">
                <div>
                  <small>{selectedProfile.department}</small>
                  <h3 id="member-profile-name">{selectedProfile.member.name}</h3>
                  <p>{selectedProfile.member.role}</p>
                </div>
              </div>
              <dl className="member-profile-details">
                <div>
                  <dt>Email</dt>
                  <dd>
                    {publicContact ? (
                      <a href={`mailto:${publicContact.email}`}>
                        {publicContact.email}
                      </a>
                    ) : (
                      "Not provided"
                    )}
                  </dd>
                </div>
                <div>
                  <dt>Phone</dt>
                  <dd>
                    {publicContact ? (
                      <a href={`tel:+213${publicContact.phone.slice(1)}`}>
                        {publicContact.phone}
                      </a>
                    ) : (
                      "Not provided"
                    )}
                  </dd>
                </div>
                <div>
                  <dt>LinkedIn</dt>
                  <dd>Not provided</dd>
                </div>
              </dl>
              {!publicContact && (
                <p className="member-profile-note">
                  Contact details are shown only when approved for public display.
                </p>
              )}
            </div>
          </div>
        )}
      </dialog>
    </>
  );
}
