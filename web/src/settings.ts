import type { Game } from "./data";

export interface Settings {
  pictures: boolean;
  singlePlayer: boolean;
  achievements: boolean;
  /** Kinds of game to leave out of New on Steam. */
  without: string[];
}

export const TASTES = ["Fantasy", "RTS", "MOBA", "MMORPG", "Idler"] as const;

export const DEFAULTS: Settings = {
  pictures: true,
  singlePlayer: true,
  achievements: true,
  without: [],
};

const NAME = "games-portal-settings";

export function loadSettings(): Settings {
  let saved: Partial<Settings>;
  try {
    saved = JSON.parse(localStorage.getItem(NAME) ?? "{}") ?? {};
  } catch {
    saved = {};
  }
  const flag = (name: "pictures" | "singlePlayer" | "achievements") => {
    const value = saved[name];
    return typeof value === "boolean" ? value : DEFAULTS[name];
  };
  return {
    pictures: flag("pictures"),
    singlePlayer: flag("singlePlayer"),
    achievements: flag("achievements"),
    without: Array.isArray(saved.without)
      ? TASTES.filter((taste) => saved.without?.includes(taste))
      : DEFAULTS.without,
  };
}

export function saveSettings(settings: Settings): void {
  try {
    localStorage.setItem(NAME, JSON.stringify(settings));
  } catch {
    // Private windows can refuse to save. The choice still holds until you leave.
  }
}

export function passesFilters(game: Game, settings: Settings): boolean {
  return (
    (!settings.singlePlayer || game.singlePlayer === true) &&
    (!settings.achievements || game.achievements === true) &&
    !game.tasteTags.some((taste) => settings.without.includes(taste))
  );
}
