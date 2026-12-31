import { useEffect, useMemo, useState, type ReactNode } from "react";
import { remember, useSignedIn } from "./aws";
import { GameCard, OwnedCard } from "./Card";
import {
  appidOf,
  getGames,
  getLeft,
  getLibrary,
  getResearch,
  type Game,
  type GamesList,
  type LeftList,
  type LibraryList,
  type OwnedGame,
} from "./data";
import { Login } from "./Login";
import { PicturesContext, usePictures } from "./pictures";
import type { Research } from "./research";
import { ResearchPanel } from "./ResearchPanel";
import {
  loadSettings,
  passesFilters,
  saveSettings,
  TASTES,
  type Settings,
} from "./settings";
import { useHidden } from "./useHidden";
import { formatMoment } from "./words";

const PAGES = { now: "Free now", new: "New on Steam", mine: "My unfinished games", settings: "Settings" };
type Page = keyof typeof PAGES;

const AMAZON_CLAIMS = "https://luna.amazon.com/claims";
const STALE_AFTER = 24 * 3600;
const PICTURES_LAST = 7 * 24 * 3600;
const PAGE_SIZE = 60;

type Loaded<T> = { state: "loading" } | { state: "failed" } | { state: "ready"; list: T | null };

/** Reads a list now, and again on each later visit. */
function useList<T>(get: () => Promise<T | null>, visit: number): Loaded<T> {
  const [loaded, setLoaded] = useState<Loaded<T>>({ state: "loading" });
  useEffect(() => {
    get().then(
      (list) => setLoaded({ state: "ready", list }),
      () => setLoaded((current) => (current.state === "ready" ? current : { state: "failed" })),
    );
  }, [get, visit]);
  return loaded;
}

/** What's in a list that the page can do without. */
const listIn = <T,>(loaded: Loaded<T>): T | null => (loaded.state === "ready" ? loaded.list : null);

/** Goes up by one each time you come back to the page, so nothing on it gets old. */
function useVisit(): number {
  const [visit, setVisit] = useState(0);
  useEffect(() => {
    const changed = () => {
      if (document.visibilityState === "visible") setVisit((count) => count + 1);
    };
    document.addEventListener("visibilitychange", changed);
    return () => document.removeEventListener("visibilitychange", changed);
  }, []);
  return visit;
}

const pageFromAddress = (): Page => {
  const name = window.location.hash.slice(1);
  return name in PAGES ? (name as Page) : "now";
};

export function App() {
  return useSignedIn() ? <Portal /> : <Login />;
}

function Portal() {
  const [page, setPage] = useState<Page>(pageFromAddress);
  const [settings, setSettings] = useState<Settings>(loadSettings);
  const visit = useVisit();
  const games = useList<GamesList>(getGames, visit);
  const library = useList<LibraryList>(getLibrary, visit);
  const left = useList<LeftList>(getLeft, visit);
  const [added, setAdded] = useState(0);
  const research = useList<Research>(getResearch, visit + added);
  const { hidden, hide, show, notice, unsaved } = useHidden(visit);
  const [now, setNow] = useState(() => Math.floor(Date.now() / 1000));

  useEffect(() => {
    const changed = () => setPage(pageFromAddress());
    window.addEventListener("hashchange", changed);
    const clock = window.setInterval(() => setNow(Math.floor(Date.now() / 1000)), 60_000);
    return () => {
      window.removeEventListener("hashchange", changed);
      window.clearInterval(clock);
    };
  }, []);

  const change = (changes: Partial<Settings>) => {
    const next = { ...settings, ...changes };
    setSettings(next);
    saveSettings(next);
  };

  const pictures = useMemo(
    () => ({ pictures: settings.pictures, hidden, hide, show }),
    [settings.pictures, hidden, hide, show],
  );

  return (
    <PicturesContext value={pictures}>
      <header>
        <h1>Free games</h1>
        <nav aria-label="Pages">
          {Object.entries(PAGES).map(([name, label]) => (
            <a key={name} href={`#${name}`} aria-current={page === name ? "page" : undefined}>
              {label}
            </a>
          ))}
        </nav>
      </header>
      <main>
        <div className="notices" role="status">
          {notice && <p>{notice}</p>}
          {unsaved > 0 && (
            <p>
              {unsaved === 1 ? "1 picture is" : `${unsaved} pictures are`} hidden on this device only, until it can be
              saved. The site tries again each time you come back to it.
            </p>
          )}
        </div>
        {page === "now" && <FreeNow games={games} now={now} />}
        {page === "new" && <NewOnSteam games={games} now={now} settings={settings} change={change} />}
        {page === "mine" && (
          <Mine
            library={library}
            left={listIn(left)}
            research={listIn(research)}
            researchAdded={() => setAdded((count) => count + 1)}
            now={now}
          />
        )}
        {page === "settings" && (
          <SettingsPage
            settings={settings}
            change={change}
            hidden={hidden}
            show={show}
            titles={titlesOf(games, library)}
          />
        )}
      </main>
    </PicturesContext>
  );
}

function titlesOf(games: Loaded<GamesList>, library: Loaded<LibraryList>): Map<string, string> {
  const all: Game[] = [];
  if (games.state === "ready" && games.list) all.push(...games.list.giveaways, ...games.list.newOnSteam);
  if (library.state === "ready" && library.list) all.push(...library.list.games);
  return new Map(all.filter((game) => game.pictureKey).map((game) => [game.pictureKey, game.title]));
}

/** Loading, failed and not-collected-yet all look the same on every page. */
function WhenReady<T extends { generated: number }>({
  loaded,
  now,
  children,
}: {
  loaded: Loaded<T>;
  now: number;
  children: (list: T) => ReactNode;
}) {
  const pictures = usePictures();
  if (loaded.state === "loading") return <p className="empty">Loading…</p>;
  if (loaded.state === "failed") return <p className="empty">This list couldn’t be loaded. Reload to try again.</p>;
  if (!loaded.list) return <p className="empty">Nothing has been collected yet. The first update fills this page.</p>;
  // Labels change, so pictures that nobody has checked for a week aren't shown.
  const recent = now - loaded.list.generated < PICTURES_LAST;
  return (
    <PicturesContext value={{ ...pictures, pictures: pictures.pictures && recent }}>
      {children(loaded.list)}
    </PicturesContext>
  );
}

function Freshness({ list, now }: { list: GamesList; now: number }) {
  const troubled = list.sources.filter((source) => !source.ok).map((source) => source.label);
  return (
    <>
      <p className="updated">Updated {formatMoment(list.generated)}</p>
      {now - list.generated > STALE_AFTER && (
        <p className="warning">This list is more than a day old, so the scheduled update may have stopped.</p>
      )}
      {troubled.length > 0 && (
        <p className="warning">
          {troubled.join(", ")} couldn’t be reached at the last update, so something may be missing.
        </p>
      )}
    </>
  );
}

function FreeNow({ games, now }: { games: Loaded<GamesList>; now: number }) {
  return (
    <WhenReady loaded={games} now={now}>
      {(list) => {
        const current = list.giveaways.filter((game) => !game.ends || game.ends > now);
        return (
          <>
            <Freshness list={list} now={now} />
            {current.length === 0 && <p className="empty">Nothing to claim right now.</p>}
            <div className="grid">
              {current.map((game) => (
                <GameCard key={game.id} game={game} now={now} showStore />
              ))}
            </div>
            <p className="aside">
              Amazon’s free games aren’t listed here yet. With Prime you can{" "}
              <a href={AMAZON_CLAIMS} target="_blank" rel="noreferrer">
                claim them on Amazon Luna
              </a>
              .
            </p>
          </>
        );
      }}
    </WhenReady>
  );
}

interface SettingsProps {
  settings: Settings;
  change: (changes: Partial<Settings>) => void;
}

function Check({ label, on, set }: { label: string; on: boolean; set: (on: boolean) => void }) {
  return (
    <label className="check">
      <input type="checkbox" checked={on} onChange={(event) => set(event.target.checked)} /> {label}
    </label>
  );
}

function MoreButton({ left, more }: { left: number; more: () => void }) {
  if (left <= 0) return null;
  return (
    <button type="button" className="more" onClick={more}>
      Show {Math.min(left, PAGE_SIZE)} more
    </button>
  );
}

function NewOnSteam({ games, now, settings, change }: { games: Loaded<GamesList>; now: number } & SettingsProps) {
  const [count, setCount] = useState(PAGE_SIZE);
  return (
    <WhenReady loaded={games} now={now}>
      {(list) => {
        const shown = list.newOnSteam.filter((game) => passesFilters(game, settings));
        return (
          <>
            <Freshness list={list} now={now} />
            <fieldset className="filters">
              <legend>Show only</legend>
              <Check label="Single-player" on={settings.singlePlayer} set={(on) => change({ singlePlayer: on })} />
              <Check label="With achievements" on={settings.achievements} set={(on) => change({ achievements: on })} />
            </fieldset>
            <fieldset className="filters">
              <legend>Leave out</legend>
              {TASTES.map((taste) => (
                <Check
                  key={taste}
                  label={taste}
                  on={settings.without.includes(taste)}
                  set={(on) =>
                    change({
                      without: TASTES.filter((other) => (other === taste ? on : settings.without.includes(other))),
                    })
                  }
                />
              ))}
            </fieldset>
            <p className="count">
              {shown.length} of {list.newOnSteam.length} new free games
            </p>
            <div className="grid">
              {shown.slice(0, count).map((game) => (
                <GameCard key={game.id} game={game} now={now} />
              ))}
            </div>
            <MoreButton left={shown.length - count} more={() => setCount(count + PAGE_SIZE)} />
          </>
        );
      }}
    </WhenReady>
  );
}

const ORDERS = {
  closest: "Closest to finished",
  recent: "Played most recently",
  name: "Name",
};
type Order = keyof typeof ORDERS;

export function inOrder(games: OwnedGame[], order: Order): OwnedGame[] {
  const by: Record<Order, (a: OwnedGame, b: OwnedGame) => number> = {
    closest: (a, b) => b.unlocked / b.total - a.unlocked / a.total || a.total - b.total,
    recent: (a, b) => b.lastPlayed - a.lastPlayed,
    name: () => 0,
  };
  return games.toSorted((a, b) => by[order](a, b) || a.title.localeCompare(b.title));
}

interface MineProps {
  library: Loaded<LibraryList>;
  left: LeftList | null;
  research: Research | null;
  researchAdded: () => void;
  now: number;
}

function Mine({ library, left, research, researchAdded, now }: MineProps) {
  const [order, setOrder] = useState<Order>("closest");
  const [search, setSearch] = useState("");
  const [count, setCount] = useState(PAGE_SIZE);
  return (
    <WhenReady loaded={library} now={now}>
      {(list) => {
        const wanted = search.trim().toLowerCase();
        const shown = inOrder(
          list.games.filter((game) => game.title.toLowerCase().includes(wanted)),
          order,
        );
        return (
          <>
            {list.generated > 0 && <p className="updated">Updated {formatMoment(list.generated)}</p>}
            {list.message && <p className="warning">{list.message}</p>}
            {list.pending > 0 && (
              <p className="warning">{list.pending} more games are still to be checked, over the next few nights.</p>
            )}
            {left && left.pending > 0 && (
              <p className="aside">
                What’s left in {left.pending} of these games is still being collected, over the next few nights.
              </p>
            )}
            <div className="filters">
              <label>
                Find a game{" "}
                <input type="search" value={search} onChange={(event) => setSearch(event.target.value)} />
              </label>
              <label>
                Order{" "}
                <select value={order} onChange={(event) => setOrder(event.target.value as Order)}>
                  {Object.entries(ORDERS).map(([name, label]) => (
                    <option key={name} value={name}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <p className="count">
              {shown.length} {shown.length === 1 ? "game" : "games"} with achievements left
            </p>
            <ResearchPanel games={shown} research={research} added={researchAdded} />
            <div className="grid">
              {shown.slice(0, count).map((game) => (
                <OwnedCard
                  key={game.id}
                  game={game}
                  counts={left?.games[appidOf(game)]}
                  research={research?.games[appidOf(game)]}
                />
              ))}
            </div>
            <MoreButton left={shown.length - count} more={() => setCount(count + PAGE_SIZE)} />
          </>
        );
      }}
    </WhenReady>
  );
}

function SettingsPage({
  settings,
  change,
  hidden,
  show,
  titles,
}: SettingsProps & {
  hidden: ReadonlySet<string> | null;
  show: (key: string) => void;
  titles: Map<string, string>;
}) {
  return (
    <div className="settings">
      <h2>Pictures</h2>
      <Check label="Show pictures on this device" on={settings.pictures} set={(on) => change({ pictures: on })} />
      <p>
        A cover only appears when Steam’s labels, tags, ratings and text for the game show no sign of sexual content or
        nudity. Violent games show theirs. A game marked mature without a reason gets a plain tile with its name, and so
        does one that couldn’t be checked. Nobody looks at the pictures themselves, so a game with the wrong labels can still show one.
      </p>
      <h2>Pictures you’ve hidden</h2>
      {hidden === null && <p>This list couldn’t be read.</p>}
      {hidden?.size === 0 && <p>None yet. Press Hide this on any picture to hide it on all your devices.</p>}
      <ul className="hidden-list">
        {[...(hidden ?? [])].map((key) => (
          <li key={key}>
            {titles.get(key) ?? `Steam game ${key.replace("steam-", "")}`}
            <button type="button" onClick={() => show(key)}>
              Allow again
            </button>
          </li>
        ))}
      </ul>
      <h2>Login</h2>
      <p>This browser remembers the password until you sign out. Safari forgets it after a week without a visit.</p>
      <button type="button" onClick={() => remember(null)}>
        Sign out
      </button>
    </div>
  );
}
