/** The lists the collector publishes, and the rules for what may be shown from them. */

import { askAws } from "./aws";
import type { Research } from "./research";

export type Store = "steam" | "epic" | "gog" | "amazon";
export type TileReason = "" | "mature" | "unclear" | "unknown" | "hidden" | "error";

export interface Rating {
  board: string;
  rating: string;
  reasons: string[];
}

export interface Game {
  id: string;
  /** Which picture this is, for the Hide this button. Empty when there's none to hide. */
  pictureKey: string;
  store: Store;
  title: string;
  url: string;
  steamUrl: string;
  kind: "game" | "addon";
  starts: number;
  ends: number;
  posted: number;
  worth: string;
  released: number;
  /** null means the game has no certain match on Steam, so nobody knows. */
  singlePlayer: boolean | null;
  achievements: boolean | null;
  tasteTags: string[];
  description: string;
  tags: string[];
  cover: string | null;
  tileReason: TileReason;
  ratings: Rating[];
  requiredAge: number;
  prime: boolean;
}

export interface OwnedGame extends Game {
  unlocked: number;
  total: number;
  hours: number;
  lastPlayed: number;
}

export interface Source {
  id: string;
  label: string;
  ok: boolean;
  updated: number;
}

export interface GamesList {
  version: 1;
  generated: number;
  sources: Source[];
  giveaways: Game[];
  newOnSteam: Game[];
}

export interface LibraryList {
  version: 1;
  generated: number;
  checked: number;
  message: string;
  pending: number;
  games: OwnedGame[];
}

/** One achievement that isn't earned yet, as Steam describes it. */
export interface Achievement {
  id: string;
  name: string;
  /** Empty when Steam keeps it secret, or the developer wrote nothing. */
  description: string;
  /** The words are sexual, so neither of them is here. */
  covered: boolean;
  /** The percentage of the game's players who have it. null when Steam didn't say. */
  share: number | null;
  /** Steam shows 0.0% for this one, in a game where others have been earned. */
  nobody: boolean;
  /** A DLC that the achievement's own words name. */
  addon: { appid: number; name: string } | null;
}

export interface LeftInGame {
  version: 1;
  checked: number;
  left: Achievement[];
  guides: { id: string; title: string }[];
}

/** Which of the achievements left in a game Steam's numbers say something about, by id. */
export interface Flags {
  /** All that can be looked up. */
  left: string[];
  nobody: string[];
  addon: string[];
}

/** The flags for each game, by Steam's number for it. */
export interface LeftList {
  version: 1;
  generated: number;
  pending: number;
  games: Record<string, Flags>;
}

/** Only our own checked copies, named after the game and their contents. */
const COVER = /^covers\/[1-9]\d{0,9}-[0-9a-f]{16}\.(jpg|png|webp)$/;

/** Where a game's cover is in AWS, or null when a plain tile has to be shown. */
export function coverPath(
  game: Pick<Game, "cover" | "pictureKey">,
  allowed: { pictures: boolean; hidden: ReadonlySet<string> | null },
): string | null {
  // If the list of hidden pictures couldn't be read, nobody knows which ones you've
  // hidden, so none are shown.
  if (!allowed.pictures || allowed.hidden === null) return null;
  if (!game.cover || !COVER.test(game.cover)) return null;
  const appid = game.cover.slice("covers/".length).split("-")[0];
  if (game.pictureKey !== `steam-${appid}`) return null;
  return allowed.hidden.has(game.pictureKey) ? null : `/${game.cover}`;
}

const STORE_HOSTS = [
  "store.steampowered.com",
  "store.epicgames.com",
  "www.gog.com",
  "itad.link",
  "isthereanydeal.com",
];

/** A link to a store, or null when it goes anywhere else. */
export function storeLink(address: string): string | null {
  try {
    const url = new URL(address);
    return url.protocol === "https:" && STORE_HOSTS.includes(url.hostname) ? url.href : null;
  } catch {
    return null;
  }
}

async function getList<T extends { version: number }>(name: string): Promise<T | null> {
  const answer = await askAws(`/data/${name}.json`, { cache: "no-store" });
  // The list isn't there until the collector has run for the first time.
  if (answer.status === 404) return null;
  if (!answer.ok) throw new Error(`the ${name} list answered ${answer.status}`);
  const list = (await answer.json()) as T;
  if (list.version !== 1) throw new Error(`the ${name} list is a version this page can't read`);
  return list;
}

export const getGames = () => getList<GamesList>("games");
export const getLibrary = () => getList<LibraryList>("library");
export const getLeft = () => getList<LeftList>("left");
export const getLeftIn = (appid: string) => getList<LeftInGame>(`left/${appid}`);
export const getResearch = () => getList<Research>("research");

export const appidOf = (game: Pick<Game, "pictureKey">) => game.pictureKey.replace("steam-", "");

export async function getCover(path: string, signal: AbortSignal): Promise<Blob> {
  const answer = await askAws(path, { signal });
  if (!answer.ok) throw new Error(`the cover answered ${answer.status}`);
  return answer.blob();
}
