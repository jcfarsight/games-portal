import type { Game } from "./data";
import { guideLinks } from "./words";

/** Official ratings with their reasons, then links to the fuller guides. */
export function Guide({ game }: { game: Game }) {
  return (
    <details className="guide">
      <summary>Parents’ guide</summary>
      {game.ratings.length > 0 ? (
        <ul>
          {game.ratings.map((line) => (
            <li key={line.board}>
              <strong>{line.rating}</strong> {line.board}
              {line.reasons.length > 0 && <span className="reasons">{line.reasons.join(", ")}</span>}
            </li>
          ))}
        </ul>
      ) : (
        <p>{game.steamUrl ? "No official rating found." : "No ratings, because this game wasn’t found on Steam."}</p>
      )}
      {game.requiredAge > 0 && <p>Its store page says ages {game.requiredAge} and up.</p>}
      <p className="guide-links">
        Look it up on{" "}
        {guideLinks(game.title).map((link, index) => (
          <span key={link.name}>
            {index > 0 && ", "}
            <a href={link.url} target="_blank" rel="noreferrer">
              {link.name}
            </a>
          </span>
        ))}
      </p>
    </details>
  );
}
