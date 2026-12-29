import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { GameCard, OwnedCard } from "./Card";
import {
  getGames,
  getLibrary,
  type Game,
  type GamesList,
  type LibraryList,
  type OwnedGame,
} from "./data";
import { getHidden, setHidden } from "./hidden";
import { PicturesContext } from "./pictures";
import {
  loadSettings,
  passesFilters,
  saveSettings,
  TASTES,
  type Settings,
} from "./settings";
import { formatMoment } from "./words";

const PAGES = { now: "Free now", new: "New on Steam", mine: "My unfinished games", settings: "Settings" };
type Page = keyof typeof PAGES;

const AMAZON_CLAIMS = "https://luna.amazon.com/claims";
const STALE_AFTER = 24 * 3600;
const PAGE_SIZE = 60;

type Loaded<T> = { state: "loading" } | { state: "failed" } | { state: "ready"; list: T | null };

function useList<T>(get: () => Promise<T | null>): Loaded<T> {
  const [loaded, setLoaded] = useState<Loaded<T>>({ state: "loading" });
  useEffect(() => {
    get().then(
      (list) => setLoaded({ state: "ready", list }),
      () => setLoaded({ state: "failed" }),
    );
  }, [get]);
  return loaded;
}

const pageFromAddress = (): Page => {
  const name = window.location.hash.slice(1);
  return name in PAGES ? (name as Page) : "now";
};

export function App() {
  const [page, setPage] = useState<Page>(pageFromAddress);
  const [settings, setSettings] = useState<Settings>(loadSettings);
  const games = useList<GamesList>(getGames);
  const library = useList<LibraryList>(getLibrary);
  const [hidden, setHiddenSet] = useState<ReadonlySet<string> | null>(null);
  const [notice, setNotice] = useState("");
  const [now, setNow] = useState(() => Math.floor(Date.now() / 1000));

  useEffect(() => {
    const changed = () => setPage(pageFromAddress());
    window.addEventListener("hashchange", changed);
    const clock = window.setInterval(() => setNow(Math.floor(Date.now() / 1000)), 60_000);
    getHidden().then(setHiddenSet, () =>
      setNotice("The list of pictures you’ve hidden couldn’t be read, so no pictures are shown. Reload to try again."),
    );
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

  const hide = useCallback((key: string) => {
    // Gone from this page straight away, whatever AWS says next.
    setHiddenSet((current) => current && new Set([...current, key]));
    setHidden(key, true).then(
      () => setNotice(""),
      () => setNotice("That picture is hidden for now, but it couldn’t be saved. Try hiding it again after a reload."),
    );
  }, []);

  const show = useCallback((key: string) => {
    setHidden(key, false).then(
      () => {
        setHiddenSet((current) => current && new Set([...current].filter((other) => other !== key)));
        setNotice("That picture can come back after the next update, if it still passes the checks.");
      },
      () => setNotice("That couldn’t be saved, so the picture is still hidden."),
    );
  }, []);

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
        <p className="notice" role="status">
          {notice}
        </p>
        {page === "now" && <FreeNow games={games} now={now} />}
        {page === "new" && <NewOnSteam games={games} now={now} settings={settings} change={change} />}
        {page === "mine" && <Mine library={library} />}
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
function WhenReady<T>({ loaded, children }: { loaded: Loaded<T>; children: (list: T) => ReactNode }) {
  if (loaded.state === "loading") return <p className="empty">Loading…</p>;
  if (loaded.state === "failed") return <p className="empty">This list couldn’t be loaded. Reload to try again.</p>;
  if (!loaded.list) return <p className="empty">Nothing has been collected yet. The first update fills this page.</p>;
  return children(loaded.list);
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
    <WhenReady loaded={games}>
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
    <WhenReady loaded={games}>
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

function Mine({ library }: { library: Loaded<LibraryList> }) {
  const [order, setOrder] = useState<Order>("closest");
  const [search, setSearch] = useState("");
  const [count, setCount] = useState(PAGE_SIZE);
  return (
    <WhenReady loaded={library}>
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
            <div className="grid">
              {shown.slice(0, count).map((game) => (
                <OwnedCard key={game.id} game={game} />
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
        A cover only appears when Steam’s labels, tags, ratings and description for that game are all clean. Everything
        else gets a plain tile with its name.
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
    </div>
  );
}
