import type { Store, TileReason } from "./data";

export const STORES: Record<Store, string> = {
  steam: "Steam",
  epic: "Epic",
  gog: "GOG",
  amazon: "Amazon",
};

export const TILE_WORDS: Record<Exclude<TileReason, "">, string> = {
  mature: "Mature content, so no picture",
  unclear: "Marked mature without a reason, so no picture",
  unknown: "Not checked, so no picture",
  hidden: "You hid this picture",
  error: "The picture couldn't be checked",
};

const day = new Intl.DateTimeFormat("en-NZ", { weekday: "short", day: "numeric", month: "short" });
const time = new Intl.DateTimeFormat("en-NZ", { hour: "numeric", minute: "2-digit" });

export const formatDay = (seconds: number) => day.format(seconds * 1000);
export const formatMoment = (seconds: number) =>
  `${day.format(seconds * 1000)}, ${time.format(seconds * 1000)}`;

export function timeLeft(ends: number, now: number): string {
  const hours = Math.floor((ends - now) / 3600);
  if (hours < 1) return "less than an hour left";
  if (hours < 48) return `${hours} ${hours === 1 ? "hour" : "hours"} left`;
  return `${Math.floor(hours / 24)} days left`;
}

/** Search pages, because these sites don't let other sites copy their guides. */
export function guideLinks(title: string): { name: string; url: string }[] {
  const words = encodeURIComponent(title);
  return [
    { name: "IMDb", url: `https://www.imdb.com/find/?q=${words}&s=tt&ttype=vg` },
    { name: "Common Sense Media", url: `https://www.commonsensemedia.org/search/${words}` },
    { name: "ESRB", url: `https://www.esrb.org/search/?searchKeyword=${words}` },
    { name: "NZ Classification Office", url: "https://www.classificationoffice.govt.nz/find-a-rating" },
  ];
}

/** The same game always gets the same colour. */
export function tileHue(title: string): number {
  let sum = 7;
  for (const character of title) sum = (sum * 31 + (character.codePointAt(0) ?? 0)) % 360;
  return sum;
}

const DATE = { day: "numeric", month: "short", year: "numeric" } as const;
const date = new Intl.DateTimeFormat("en-NZ", DATE);
const dayOnly = new Intl.DateTimeFormat("en-NZ", { ...DATE, timeZone: "UTC" });
export const formatDate = (seconds: number) => date.format(seconds * 1000);

/** For a day without a time, such as 2027-01-31, which is the same day everywhere. */
export function formatDayOnly(day: string): string {
  const moment = Date.parse(`${day}T00:00:00Z`);
  return Number.isNaN(moment) ? "an unknown day" : dayOnly.format(moment);
}

/** Steam rounds to one decimal place, so 0.0% can still be a few people. */
export const formatShare = (share: number) => (share < 0.1 ? "Fewer than 0.1%" : `${share.toFixed(1)}%`);
