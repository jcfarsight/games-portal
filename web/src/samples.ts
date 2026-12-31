import type { Achievement, Game, GamesList, LeftInGame, LibraryList, OwnedGame } from "./data";

export const NOW = Math.floor(Date.now() / 1000);

export function game(changes: Partial<Game> = {}): Game {
  return {
    id: "steam-10",
    pictureKey: "steam-10",
    store: "steam",
    title: "Paper Trains",
    url: "https://store.steampowered.com/app/10/",
    steamUrl: "https://store.steampowered.com/app/10/",
    kind: "game",
    starts: 0,
    ends: 0,
    posted: 0,
    worth: "",
    released: NOW - 86400,
    singlePlayer: true,
    achievements: true,
    tasteTags: [],
    description: "Build a tiny railway.",
    tags: ["Casual"],
    cover: "covers/10-0123456789abcdef.jpg",
    tileReason: "",
    ratings: [],
    requiredAge: 0,
    prime: false,
    ...changes,
  };
}

export function owned(changes: Partial<OwnedGame> = {}): OwnedGame {
  return { ...game(), unlocked: 9, total: 10, hours: 4, lastPlayed: NOW - 86400, ...changes };
}

export function gamesList(changes: Partial<GamesList> = {}): GamesList {
  return {
    version: 1,
    generated: NOW - 60,
    sources: [{ id: "epic", label: "Epic", ok: true, updated: NOW }],
    giveaways: [],
    newOnSteam: [],
    ...changes,
  };
}

export function libraryList(changes: Partial<LibraryList> = {}): LibraryList {
  return { version: 1, generated: NOW - 60, checked: NOW - 60, message: "", pending: 0, games: [], ...changes };
}

export function achievement(changes: Partial<Achievement> = {}): Achievement {
  return {
    id: "ACH_1",
    name: "Last Train",
    description: "Reach the end of the line.",
    covered: false,
    share: 12.3,
    nobody: false,
    addon: null,
    ...changes,
  };
}

export function leftInGame(changes: Partial<LeftInGame> = {}): LeftInGame {
  return { version: 1, checked: NOW - 60, left: [achievement()], guides: [], ...changes };
}
