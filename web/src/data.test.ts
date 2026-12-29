import { describe, expect, it } from "vitest";
import { coverAddress, storeLink } from "./data";
import { DEFAULTS, loadSettings, passesFilters, saveSettings } from "./settings";
import { game } from "./samples";
import { guideLinks, timeLeft } from "./words";

const allowed = { pictures: true, hidden: new Set<string>() };

describe("which pictures may be shown", () => {
  it("shows our own checked copy", () => {
    expect(coverAddress(game(), allowed)).toBe("/covers/10-0123456789abcdef.jpg");
  });

  it.each([
    null,
    "",
    "https://example.com/x.jpg",
    "//example.com/covers/10-0123456789abcdef.jpg",
    "covers/../covers/10-0123456789abcdef.jpg",
    "covers/10-0123456789abcdef.svg",
    "covers/10.jpg",
    "covers/11-0123456789abcdef.jpg",
    "covers/10-0123456789abcdef.jpg?x",
    "covers/10-0123456789abcdef.jpg\n",
  ])("never shows %j", (cover) => {
    expect(coverAddress(game({ cover }), allowed)).toBeNull();
  });

  it("shows nothing that's hidden, switched off, or when the hidden list is unknown", () => {
    expect(coverAddress(game(), { ...allowed, hidden: new Set(["steam-10"]) })).toBeNull();
    expect(coverAddress(game(), { ...allowed, hidden: null })).toBeNull();
    expect(coverAddress(game(), { ...allowed, pictures: false })).toBeNull();
  });
});

describe("links", () => {
  it("only lead to the stores", () => {
    expect(storeLink("https://www.gog.com/en/game/x")).toBe("https://www.gog.com/en/game/x");
    for (const address of ["http://www.gog.com/x", "https://gog.com.example.com", "javascript:alert(1)", ""]) {
      expect(storeLink(address)).toBeNull();
    }
  });

  it("carry any title safely", () => {
    const [imdb, csm] = guideLinks("Salt & Sanctuary: 100% / #1?");
    expect(new URL(imdb!.url).searchParams.get("q")).toBe("Salt & Sanctuary: 100% / #1?");
    expect(csm!.url).toBe(
      "https://www.commonsensemedia.org/search/Salt%20%26%20Sanctuary%3A%20100%25%20%2F%20%231%3F",
    );
  });
});

describe("filters", () => {
  it("start with single-player games that have achievements", () => {
    localStorage.clear();
    expect(loadSettings()).toEqual(DEFAULTS);
    expect(passesFilters(game(), DEFAULTS)).toBe(true);
    expect(passesFilters(game({ singlePlayer: false }), DEFAULTS)).toBe(false);
    expect(passesFilters(game({ achievements: null }), DEFAULTS)).toBe(false);
  });

  it("can leave out kinds of game", () => {
    const settings = { ...DEFAULTS, without: ["MOBA"] };
    expect(passesFilters(game({ tasteTags: ["MOBA"] }), settings)).toBe(false);
    expect(passesFilters(game({ tasteTags: ["RTS"] }), settings)).toBe(true);
  });

  it("are remembered, and survive nonsense", () => {
    saveSettings({ ...DEFAULTS, pictures: false, without: ["RTS"] });
    expect(loadSettings()).toEqual({ ...DEFAULTS, pictures: false, without: ["RTS"] });
    for (const saved of ["{", "null", "[]", '{"pictures":"yes","without":"RTS"}']) {
      localStorage.setItem("games-portal-settings", saved);
      expect(loadSettings()).toEqual(DEFAULTS);
    }
  });
});

it("says how long is left", () => {
  expect(timeLeft(1800, 0)).toBe("less than an hour left");
  expect(timeLeft(3600, 0)).toBe("1 hour left");
  expect(timeLeft(47 * 3600, 0)).toBe("47 hours left");
  expect(timeLeft(72 * 3600, 0)).toBe("3 days left");
});
