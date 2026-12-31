import { appidOf, storeLink, type Flags, type Game, type OwnedGame } from "./data";
import { Guide } from "./Guide";
import { Left } from "./Left";
import { Picture } from "./Picture";
import { countLabels, type Research } from "./research";
import type { Loaded } from "./useList";
import { formatDay, formatMoment, STORES, timeLeft } from "./words";

function When({ game, now }: { game: Game; now: number }) {
  if (game.ends) {
    const soon = game.ends - now < 48 * 3600;
    return (
      <p className={soon ? "when soon" : "when"}>
        Free until {formatMoment(game.ends)} <span>({timeLeft(game.ends, now)})</span>
      </p>
    );
  }
  if (game.posted) {
    return <p className="when">Posted {formatDay(game.posted)}, with no end date, so it may have finished</p>;
  }
  return game.released ? <p className="when">Released {formatDay(game.released)}</p> : null;
}

export function GameCard({ game, now, showStore }: { game: Game; now: number; showStore?: boolean }) {
  const link = storeLink(game.url);
  return (
    <article className="card">
      <Picture game={game} />
      <div className="card-body">
        <h2>
          {link ? (
            <a href={link} target="_blank" rel="noreferrer">
              {game.title}
            </a>
          ) : (
            game.title
          )}
        </h2>
        <When game={game} now={now} />
        <p className="facts">
          {showStore && <span className={`store ${game.store}`}>{STORES[game.store]}</span>}
          {game.kind === "addon" && <span>Add-on, needs the main game</span>}
          {game.prime && <span>Needs Prime</span>}
          {game.worth && <span>Usually {game.worth}</span>}
          {game.tags.map((tag) => (
            <span key={tag}>{tag}</span>
          ))}
        </p>
        {game.description && <p className="description">{game.description}</p>}
        <Guide game={game} />
      </div>
    </article>
  );
}

interface OwnedCardProps {
  game: OwnedGame;
  flags?: Flags;
  research: Loaded<Research>;
  /** Goes up each time you come back to the page. */
  visit: number;
}

export function OwnedCard({ game, flags, research, visit }: OwnedCardProps) {
  const left = game.total - game.unlocked;
  const appid = appidOf(game);
  const found = research.state === "ready" ? research.list?.games[appid] : undefined;
  const counts = flags && countLabels(flags, found);
  const labels = counts
    ? [
        counts.broken > 0 && [`${counts.broken} broken`, "bad"],
        counts.maybeBroken > 0 && [`${counts.maybeBroken} may be broken`, "doubt"],
        counts.addon > 0 && [`${counts.addon} ${counts.addon === 1 ? "needs" : "need"} DLC`, "bad"],
        counts.maybeAddon > 0 && [`${counts.maybeAddon} may need DLC`, "doubt"],
      ].filter((label) => label !== false)
    : [];
  return (
    <article className="card">
      <Picture game={game} />
      <div className="card-body">
        <h2>
          <a
            href={`https://steamcommunity.com/my/stats/${encodeURIComponent(appid)}/achievements`}
            target="_blank"
            rel="noreferrer"
          >
            {game.title}
          </a>
        </h2>
        <progress max={game.total} value={game.unlocked} aria-label={`Achievements in ${game.title}`} />
        <p className="when">
          {game.unlocked} of {game.total} earned, {left} to go
        </p>
        <p className="facts">
          <span>{game.hours > 0 ? `${game.hours} hours played` : "Not played yet"}</span>
          {game.lastPlayed > 0 && <span>Last played {formatDay(game.lastPlayed)}</span>}
        </p>
        {labels.length > 0 && (
          <p className="labels">
            {labels.map(([words, kind]) => (
              <span key={words} className={`label ${kind}`}>
                {words}
              </span>
            ))}
          </p>
        )}
        <Left appid={appid} found={found} research={research.state} visit={visit} />
        <Guide game={game} />
      </div>
    </article>
  );
}
