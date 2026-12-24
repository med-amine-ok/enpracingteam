import { Counter } from "@/components/anim";
import { LAST_SEASON } from "@/lib/content";

const ordinal = (n: number) => (n % 100 >= 11 && n % 100 <= 13 ? "th" : (["th", "st", "nd", "rd"][n % 10] ?? "th"));

function Rank({ rank, of }: { rank: number; of: number }) {
  return (
    <span className="board-val">
      <Counter value={rank} />
      <sup>{ordinal(rank)}</sup>
      <small>/ {of}</small>
    </span>
  );
}

/** FS UK 2026 results: overall first, then scrutineering (optional) and the event rankings. */
export default function Results({ scrutineering = false }: { scrutineering?: boolean }) {
  const { overall, stages, rankings } = LAST_SEASON;
  return (
    <div className="board">
      <div className="board-head">
        <span>FS UK 2026</span>
        <span>Result</span>
      </div>
      <ul className="board-rows">
        <li className="board-total">
          <span className="board-pos-n">FS</span>
          <span className="board-key">{overall.key}</span>
          <Rank rank={overall.rank} of={overall.of} />
        </li>
        {scrutineering && (
          <>
            <li>
              <span className="board-pos-n">SC</span>
              <span className="board-key">Technical scrutineering</span>
              <span className="board-val">
                <Counter value={stages.scrutineering} />
                <sup>%</sup>
              </span>
            </li>
            <li>
              <span className="board-pos-n">CH</span>
              <span className="board-key">Chassis ticket</span>
              <span className="stage-ok">
                <span className="check" aria-hidden /> {stages.chassis}
              </span>
            </li>
          </>
        )}
        {rankings.map((r, i) => (
          <li key={r.key}>
            <span className="board-pos-n">{String(i + 1).padStart(2, "0")}</span>
            <span className="board-key">{r.key}</span>
            <Rank rank={r.rank} of={r.of} />
          </li>
        ))}
      </ul>
    </div>
  );
}
