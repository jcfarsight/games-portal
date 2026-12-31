import { useCallback, useState, type ReactNode } from "react";
import { getLeftIn, type Achievement, type LeftInGame } from "./data";
import { discussionsLink, guideLink, guidesLink, sourceLink, type Finding, type ResearchedGame } from "./research";
import { useList } from "./useList";
import { formatDate, formatDayOnly, formatShare } from "./words";

const Away = ({ to, children }: { to: string; children: ReactNode }) => (
  <a href={to} target="_blank" rel="noreferrer">
    {children}
  </a>
);

interface Props {
  appid: string;
  found?: ResearchedGame;
  /** Whether everything that was looked up has been read. */
  research: "loading" | "failed" | "ready";
  visit: number;
}

/** The achievements left in one game. They're fetched when you open it. */
export function Left(props: Props) {
  const [open, setOpen] = useState(false);
  return (
    <details className="guide left" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>What’s left</summary>
      {open && <List {...props} />}
    </details>
  );
}

function List({ appid, found, research, visit }: Props) {
  const loaded = useList<LeftInGame>(
    useCallback(() => getLeftIn(appid), [appid]),
    visit,
  );
  if (loaded.state === "loading") return <p>Loading…</p>;
  if (loaded.state === "failed") return <p>This couldn’t be loaded. Close it and open it to try again.</p>;
  const { list } = loaded;
  if (!list) return <p>Not collected yet. It usually takes a few nights, and Steam doesn’t share it for a game you’ve marked private.</p>;
  return (
    <>
      {list.left.length === 0 && <p>Nothing. You’ve earned them all since the last update.</p>}
      {research === "failed" && list.left.length > 0 && (
        <p>What was looked up about these couldn’t be loaded. Reload to try again.</p>
      )}
      <ul>
        {list.left.map((one) => (
          <Line key={one.id} appid={appid} one={one} found={found?.[one.id]} known={research === "ready"} />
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

function Line({ appid, one, found, known }: { appid: string; one: Achievement; found?: Finding; known: boolean }) {
  return (
    <li>
      <strong>{one.covered ? "Name not shown" : one.name || "No name"}</strong>
      {one.share !== null && <span className="share">{formatShare(one.share)} of players have it</span>}
      <p>
        {one.covered
          ? "Its words may be sexual. The game’s name above links to it on Steam."
          : one.description || "Steam doesn’t say how to get this one."}
      </p>
      {!one.covered && found?.hint && <p className="hint">{found.hint}</p>}
      <Broken one={one} found={found} />
      <Addon one={one} found={found} />
      <p className="share">
        {found && <Sources found={found} />}
        {!found && known && !one.covered && "Nobody has looked up hints, faults or DLC for this one yet. "}
        {!one.covered && (
          <Away to={discussionsLink(appid, `${one.name} achievement`)}>Search the discussions</Away>
        )}
      </p>
    </li>
  );
}

/** What was looked up counts for more than what Steam's numbers suggest. */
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
  if (one.nobody) {
    return (
      <p>
        <span className="label doubt">May be broken</span> Hardly anyone has it, though people have earned others in
        this game. It could also be new, or very hard.
      </p>
    );
  }
  return found ? <p className="share">Nothing found on whether it works.</p> : null;
}

function Addon({ one, found }: { one: Achievement; found?: Finding }) {
  const known = found?.addon;
  if (known === null) return <p className="share">Doesn’t seem to need a DLC.</p>;
  const addon = known ?? one.addon;
  if (!addon) return found ? <p className="share">Nothing found on whether it needs a DLC.</p> : null;
  return (
    <p>
      <span className={known ? "label bad" : "label doubt"}>{known ? "Needs DLC" : "May need DLC"}</span>{" "}
      {addon.appid ? <Away to={`https://store.steampowered.com/app/${addon.appid}/`}>{addon.name}</Away> : addon.name}
      {!known && ", because its name or description mentions it"}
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
      Looked up on {formatDayOnly(found.checked)}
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
