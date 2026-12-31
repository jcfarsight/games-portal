/**
 * What was found out about achievements by reading guides and forums, one game at a time.
 *
 * The page makes a list of what still needs looking up, and takes the answers back as a
 * file. README.md describes both. api/research.py checks the answers before they're saved.
 */

import { tellAws } from "./aws";
import { appidOf, getLeftIn, getResearch, type OwnedGame } from "./data";

export interface Finding {
  /** The day it was looked up, such as 2027-01-31. */
  checked: string;
  hint?: string;
  broken?: "yes" | "maybe" | "no";
  why?: string;
  /** null means it was looked into, and no DLC is needed. */
  addon?: { name: string; appid?: number } | null;
  sources?: { title: string; url: string }[];
}

/** Findings by Steam's id for the achievement. */
export type ResearchedGame = Record<string, Finding>;

export interface Research {
  version: 1;
  games: Record<string, ResearchedGame>;
}

const GAMES_AT_ONCE = 20;
const ACHIEVEMENTS_AT_ONCE = 300;

/** The first games in this order with something that hasn't been looked up. */
export async function gamesToResearch(games: OwnedGame[], research: Research | null) {
  const wanted = [];
  let count = 0;
  for (const game of games) {
    const appid = appidOf(game);
    const known = research?.games[appid] ?? {};
    // Nothing earned since, and everything looked up, so there's no need to ask AWS.
    if (Object.keys(known).length >= game.total) continue;
    const list = await getLeftIn(appid);
    const left = (list?.left ?? []).filter((one) => !one.covered && !Object.hasOwn(known, one.id));
    if (left.length === 0) continue;
    if (count > 0 && count + left.length > ACHIEVEMENTS_AT_ONCE) break;
    count += left.length;
    wanted.push({
      appid: Number(appid),
      title: game.title,
      guides: (list?.guides ?? []).map((guide) => ({ ...guide, url: guideLink(guide.id) })),
      achievements: left.map(({ id, name, description, share }) => ({ id, name, description, share })),
    });
    if (wanted.length === GAMES_AT_ONCE) break;
  }
  return wanted;
}

/** Adds a file of answers to what's already saved. Says how many games were in it. */
export async function addResearch(file: Blob): Promise<number> {
  let added: Record<string, ResearchedGame>;
  try {
    added = (JSON.parse(await file.text()) as Research).games;
  } catch {
    throw new Problem("That file isn’t a list of answers.");
  }
  if (typeof added !== "object" || added === null) throw new Problem("That file isn’t a list of answers.");
  // Read again first, so that nothing added from another device is lost.
  const saved = (await getResearch())?.games ?? {};
  const games = { ...saved };
  for (const [appid, game] of Object.entries(added)) {
    games[appid] = { ...saved[appid], ...game };
  }
  const answer = await tellAws("/api/research", { games });
  if (answer.status === 400) throw new Problem(((await answer.json()) as { error: string }).error);
  if (!answer.ok) throw new Error(`the research answered ${answer.status}`);
  return Object.keys(added).length;
}

/** Something wrong with the file, in words for the page. */
export class Problem extends Error {}

export const guideLink = (id: string) => `https://steamcommunity.com/sharedfiles/filedetails/?id=${encodeURIComponent(id)}`;

export const guidesLink = (appid: string) =>
  `https://steamcommunity.com/app/${encodeURIComponent(appid)}/guides/?browsesort=trend&requiredtags%5B%5D=Achievements`;

export const discussionsLink = (appid: string, words: string) =>
  `https://steamcommunity.com/app/${encodeURIComponent(appid)}/discussions/search/?q=${encodeURIComponent(words)}`;

/** An ordinary web address to follow, or null. */
export function sourceLink(address: string): URL | null {
  try {
    const url = new URL(address);
    return url.protocol === "https:" && !url.username && !url.password ? url : null;
  } catch {
    return null;
  }
}
