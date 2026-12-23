import { Item, Stagger } from "@/components/anim";
import { THIS_SEASON } from "@/lib/content";

/** The three projects of season 2026|27, each with its small animated drawing. */
export default function Projects() {
  return (
    <Stagger className="proj-grid">
        {THIS_SEASON.map((p) => (
          <Item as="article" className={`proj proj-${p.code.toLowerCase()}`} key={p.code}>
            {p.code === "ROV" && (
              <span className="water" aria-hidden>
                <i className="water-caustics" />
                <i className="water-wave" />
                <i className="water-bubbles" />
              </span>
            )}
            {p.code === "IC" && (
              <span className="project-animation project-engine" aria-hidden>
                <svg viewBox="0 0 260 150" fill="none">
                  <rect className="engine-case" x="32" y="24" width="156" height="91" rx="8" />
                  <path className="engine-head" d="M42 35h136M42 105h136" />
                  <g className="engine-cylinder">
                    <rect x="47" y="38" width="27" height="48" rx="4" />
                    <rect x="91" y="38" width="27" height="48" rx="4" />
                    <rect x="135" y="38" width="27" height="48" rx="4" />
                  </g>
                  <g className="engine-pistons">
                    <rect className="piston piston-one" x="52" y="48" width="17" height="11" rx="2" />
                    <rect className="piston piston-two" x="96" y="48" width="17" height="11" rx="2" />
                    <rect className="piston piston-three" x="140" y="48" width="17" height="11" rx="2" />
                  </g>
                  <path className="engine-crankshaft" d="M42 98h136" />
                  <path className="engine-rod engine-rod-one" d="M60 59v37" />
                  <path className="engine-rod engine-rod-two" d="M104 59v37" />
                  <path className="engine-rod engine-rod-three" d="M148 59v37" />
                  <g className="engine-crank">
                    <circle className="engine-flywheel" cx="207" cy="98" r="22" />
                    <path d="M207 82v16l12 8" />
                    <circle cx="207" cy="98" r="4" />
                  </g>
                </svg>
              </span>
            )}
            {p.code === "EV" && (
              <span className="project-animation project-battery" aria-hidden>
                <svg viewBox="0 0 240 140" fill="none">
                  <path className="ev-circuit ev-circuit-one" d="M18 45h24l12 12h16m106 28h23l14-14h14" />
                  <path className="ev-circuit ev-circuit-two" d="M24 106h30l13-13h12m94-63h22l14 14h13" />
                  <rect className="ev-battery-case" x="65" y="34" width="112" height="74" rx="9" />
                  <path className="ev-terminal" d="M177 57h9v28h-9" />
                  <rect className="ev-cell ev-cell-one" x="76" y="46" width="22" height="50" rx="3" />
                  <rect className="ev-cell ev-cell-two" x="105" y="46" width="22" height="50" rx="3" />
                  <rect className="ev-cell ev-cell-three" x="134" y="46" width="22" height="50" rx="3" />
                  <path className="ev-bolt" d="m119 42-19 31h15l-7 25 31-39h-17l8-17z" />
                  <circle className="ev-node ev-node-one" cx="47" cy="45" r="3" />
                  <circle className="ev-node ev-node-two" cx="203" cy="87" r="3" />
                </svg>
              </span>
            )}
            <div className="proj-top">
              <span className="proj-n">{p.n}</span>
              <span className="proj-status">{p.status}</span>
            </div>
            <span className="proj-code">{p.code}</span>
            <h3>{p.title}</h3>
            <p>{p.text}</p>
            <ul className="proj-tags">
              {p.tags.map((t) => (
                <li key={t}>{t}</li>
              ))}
            </ul>
          </Item>
        ))}
    </Stagger>
  );
}
