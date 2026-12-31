import { useState } from "react";
import { appidOf, getLeftIn, type Achievement, type LeftInGame, type OwnedGame } from "./data";
import { discussionsLink, guideLink, guidesLink, sourceLink, type Finding, type ResearchedGame } from "./research";
import { formatDate, formatShare } from "./words";

type Loaded = "no" | "loading" | "failed" | "missing" | LeftInGame;

const Away = ({ to, children }: { to: string; children: React.ReactNode }) => (
  <a href={to} target="_blank" rel="noreferrer">
    {children}
  </a>
);

/** The achievements left in one game. They're fetched when you open it. */
export function Left({ game, research }: { game: OwnedGame; research?: ResearchedGame }) {
  const [loaded, setLoaded] = useState<Loaded>("no");
  const appid = appidOf(game);

  const load = () => {
    setLoaded("loading");
    getLeftIn(appid).then(
      (list) => setLoaded(list ?? "missing"),
      () => setLoaded("failed"),
    );
  };

  return (
    <details
      className="guide left"
      onToggle={(event) => {
        if (event.currentTarget.open && (loaded === "no" || loaded === "failed" || loaded === "missing")) load();
      }}
    >
      <summary>What’s left</summary>
      {loaded === "loading" && <p>Loading…</p>}
      {loaded === "failed" && <p>This couldn’t be loaded. Close it and open it to try again.</p>}
      {loaded === "missing" && <p>Not collected yet. It should be here within a few nights.</p>}
      {typeof loaded === "object" && <List appid={appid} list={loaded} research={research} />}
    </details>
  );
}

function List({ appid, list, research }: { appid: string; list: LeftInGame; research?: ResearchedGame }) {
  return (
    <>
      {list.left.length === 0 && <p>Nothing. You’ve earned them all since the last update.</p>}
      <ul>
        {list.left.map((one) => (
          <Line key={one.id} appid={appid} one={one} found={research?.[one.id]} />
        ))}
      </ul>
      <p className="guide-links">
        {list.guides.length > 0 && (
          <>
            Best rated guides:{" "}
            {list.guides.map((guide) => (
              <span key={guide.id}>
                <Away to={guideLink(guide.id)}>{guide.title}</Away>,{" "}
              </span>
            ))}
            or{" "}
          </>
        )}
        <Away to={guidesLink(appid)}>{list.guides.length > 0 ? "all of them" : "Guides on Steam"}</Away>
      </p>
      <p className="updated">From Steam on {formatDate(list.checked)}</p>
    </>
  );
}

function Line({ appid, one, found }: { appid: string; one: Achievement; found?: Finding }) {
  if (one.covered) {
    return (
      <li>
        <strong>Name not shown</strong>
        <p>Its words may be sexual. The game’s name above links to it on Steam.</p>
      </li>
    );
  }
  const share = one.share === null ? "" : `${formatShare(one.share)} of players have it`;
  return (
    <li>
      <strong>{one.name || "No name"}</strong>
      {share && <span className="share">{share}</span>}
      <p>{one.description || "Steam doesn’t say how to get this one."}</p>
      {found?.hint && <p className="hint">{found.hint}</p>}
      <Broken one={one} found={found} />
      <Addon one={one} found={found} />
      <p className="share">
        {found ? <Sources found={found} /> : "Nobody has looked up hints, faults or DLC for this one yet. "}
        <Away to={discussionsLink(appid, `${one.name} achievement`)}>Search the discussions</Away>
      </p>
    </li>
  );
}

/** What was researched counts for more than what Steam's numbers suggest. */
function Broken({ one, found }: { one: Achievement; found?: Finding }) {
  if (found?.broken === "yes" || found?.broken === "maybe") {
    return (
      <p>
        <span className={found.broken === "yes" ? "label bad" : "label doubt"}>
          {found.broken === "yes" ? "Broken" : "May be broken"}
        </span>{" "}
        {found.why}
      </p>
    );
  }
  if (found?.broken === "no") return <p className="share">No sign that it’s broken.</p>;
  if (!one.nobody) return null;
  return (
    <p>
      <span className="label doubt">May be broken</span> Hardly anyone has it, though people have earned others in this
      game. It could also be new, or very hard.
    </p>
  );
}

function Addon({ one, found }: { one: Achievement; found?: Finding }) {
  const known = found?.addon;
  if (known === null) return <p className="share">Doesn’t need a DLC.</p>;
  const addon = known ?? one.addon;
  if (!addon) return null;
  return (
    <p>
      <span className={known ? "label bad" : "label doubt"}>{known ? "Needs DLC" : "May need DLC"}</span>{" "}
      {addon.appid ? <Away to={`https://store.steampowered.com/app/${addon.appid}/`}>{addon.name}</Away> : addon.name}
      {!known && ", because its description mentions it"}
    </p>
  );
}

function Sources({ found }: { found: Finding }) {
  const sources = (found.sources ?? []).flatMap((source) => {
    const url = sourceLink(source.url);
    return url ? [{ title: source.title, url }] : [];
  });
  return (
    <>
      Looked up on {formatDate(Date.parse(`${found.checked}T12:00:00Z`) / 1000)}
      {sources.length > 0 && ", from "}
      {sources.map(({ title, url }, index) => (
        <span key={url.href}>
          {index > 0 && ", "}
          <Away to={url.href}>{title}</Away> ({url.hostname.replace(/^www\./, "")})
        </span>
      ))}
      .{" "}
    </>
  );
}
