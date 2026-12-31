/**
 * What was found out about achievements by reading guides and forums, one game at a time.
 *
 * The page makes a list of what still needs looking up, and takes the answers back as a
 * file. README.md describes both. api/research.py checks the answers before they're saved.
 */

import { tellAws } from "./aws";
import { appidOf, getLeftIn, getResearch, type Flags, type LeftList, type OwnedGame } from "./data";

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

/**
 * How many of the achievements left in a game have each label. What was looked up replaces
 * what Steam's numbers could only suggest.
 */
export function countLabels(flags: Flags, found: ResearchedGame = {}) {
  const counts = { broken: 0, maybeBroken: 0, addon: 0, maybeAddon: 0 };
  for (const id of new Set([...flags.left, ...flags.nobody, ...flags.addon])) {
    const { broken = flags.nobody.includes(id) ? "maybe" : "no", addon } = found[id] ?? {};
    if (broken === "yes") counts.broken += 1;
    if (broken === "maybe") counts.maybeBroken += 1;
    if (addon) counts.addon += 1;
    if (addon === undefined && flags.addon.includes(id)) counts.maybeAddon += 1;
  }
  return counts;
}

/** The first games in this order with something that hasn't been looked up. */
export async function gamesToResearch(games: OwnedGame[], flags: LeftList | null, research: Research | null) {
  const wanted = [];
  let count = 0;
  for (const game of games) {
    const appid = appidOf(game);
    const known = research?.games[appid] ?? {};
    const ids = new Set(flags?.games[appid]?.left.filter((id) => !Object.hasOwn(known, id)));
    if (ids.size === 0) continue;
    if (count > 0 && count + ids.size > ACHIEVEMENTS_AT_ONCE) break;
    const list = await getLeftIn(appid);
    const left = (list?.left ?? []).filter((one) => ids.has(one.id));
    if (left.length === 0) continue;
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

const isObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

/** The games in a file of answers. api/research.py checks what's inside each of them. */
function readAnswers(text: string): Record<string, ResearchedGame> {
  let file: unknown;
  try {
    file = JSON.parse(text);
  } catch {
    file = null;
  }
  const games = isObject(file) ? file.games : null;
  if (!isObject(games) || Object.keys(games).length === 0 || !Object.values(games).every(isObject)) {
    throw new Problem("That file isn’t a list of answers.");
  }
  return games as Record<string, ResearchedGame>;
}

/** Adds a file of answers to what's already saved. Says how many games were in it. */
export async function addResearch(file: Blob): Promise<number> {
  const added = readAnswers(await file.text());
  // Read again first, so that nothing added from another device is lost.
  const games = { ...(await getResearch())?.games };
  for (const [appid, found] of Object.entries(added)) games[appid] = { ...games[appid], ...found };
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
