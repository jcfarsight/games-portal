import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createHash } from "node:crypto";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App, inOrder } from "./App";
import { remember } from "./aws";
import { game, gamesList, libraryList, NOW, owned } from "./samples";

vi.mock("../aws.json", () => ({ address: "https://aws.test", default: { address: "https://aws.test" } }));

const AWS = "https://aws.test";
const COVER = "/covers/10-0123456789abcdef.jpg";
const basic = (password: string) => `Basic ${btoa(`games:${password}`)}`;

type Answers = Record<string, { status?: number; body?: unknown }>;
let answers: Answers;
let sent: { url: string; init: RequestInit }[];

beforeEach(() => {
  localStorage.clear();
  remember("right");
  window.location.hash = "";
  sent = [];
  // Every picture counts as being on screen, and its address shows which cover it is.
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(private seen: (entries: { isIntersecting: boolean }[]) => void) {}
      observe = () => this.seen([{ isIntersecting: true }]);
      disconnect = () => {};
    },
  );
  URL.createObjectURL = (picture) => `blob:${(picture as File).name}`;
  URL.revokeObjectURL = vi.fn();
  answers = {
    "/data/games.json": { body: gamesList({ giveaways: [game({ ends: NOW + 86400 })] }) },
    "/data/library.json": { body: libraryList({ games: [owned()] }) },
    "/api/hidden": { body: { hidden: [] } },
    "/api/hide": { body: { hidden: ["steam-10"] } },
    "/api/show": { body: { hidden: [] } },
  };
  vi.stubGlobal("fetch", async (address: string, init: RequestInit = {}) => {
    expect(address.startsWith(`${AWS}/`)).toBe(true);
    const url = address.slice(AWS.length);
    sent.push({ url, init });
    if ((init.headers as Record<string, string>).authorization !== basic("right")) {
      return new Response("", { status: 401 });
    }
    if (url.startsWith("/covers/") && !(url in answers)) {
      return { ok: true, status: 200, blob: async () => new File(["x"], url) } as unknown as Response;
    }
    const { status = 200, body } = answers[url]!;
    return new Response(JSON.stringify(body ?? {}), { status });
  });
});

afterEach(cleanup);

const pictures = () => [...document.querySelectorAll("img")].map((image) => image.getAttribute("src"));

async function open(page = "") {
  window.location.hash = page;
  render(<App />);
  await waitFor(() => expect(screen.queryByText("Loading…")).toBeNull());
  await act(async () => {});
}

it("shows what's free now, with its picture and end time", async () => {
  await open();
  expect(screen.getByRole("link", { name: "Paper Trains" }).getAttribute("href")).toBe(
    "https://store.steampowered.com/app/10/",
  );
  await waitFor(() => expect(pictures()).toEqual([`blob:${COVER}`]));
  expect(screen.getByText(/Free until/)).toBeTruthy();
});

it("shows no pictures at all until the hidden list has arrived", async () => {
  let arrive = (_: Response) => {};
  const normal = globalThis.fetch;
  vi.stubGlobal("fetch", (url: string, init?: RequestInit) =>
    url === `${AWS}/api/hidden` ? new Promise<Response>((resolve) => (arrive = resolve)) : normal(url, init),
  );
  await open();
  expect(screen.getByRole("link", { name: "Paper Trains" })).toBeTruthy();
  expect(pictures()).toEqual([]);
  await act(async () => arrive(new Response('{"hidden":[]}')));
  await waitFor(() => expect(pictures()).toHaveLength(1));
});

it.each([{ status: 500 }, { status: 403 }, { body: {} }, { body: { hidden: "steam-10" } }])(
  "shows no pictures when the hidden list can't be read (%j)",
  async (answer) => {
    answers["/api/hidden"] = answer;
    await open();
    expect(pictures()).toEqual([]);
    expect(screen.getByRole("status").textContent).toMatch(/no pictures are shown/);
  },
);

it("hides a picture at once and tells AWS", async () => {
  await open();
  fireEvent.click(screen.getByRole("button", { name: "Hide the picture for Paper Trains" }));
  expect(pictures()).toEqual([]);
  expect(screen.getByText("You hid this picture")).toBeTruthy();
  await waitFor(() => expect(sent.at(-1)!.url).toBe("/api/hide"));
  const { init } = sent.at(-1)!;
  expect(init.body).toBe('{"key":"steam-10"}');
  expect((init.headers as Record<string, string>)["x-amz-content-sha256"]).toBe(
    createHash("sha256").update('{"key":"steam-10"}').digest("hex"),
  );
});

it("hides the same picture on every page", async () => {
  await open();
  fireEvent.click(screen.getByRole("button", { name: "Hide the picture for Paper Trains" }));
  window.location.hash = "mine";
  await waitFor(() => expect(screen.getByText("9 of 10 earned, 1 to go")).toBeTruthy());
  expect(pictures()).toEqual([]);
});

it("keeps a picture hidden when AWS can't be told, says so, and tries again on the next visit", async () => {
  answers["/api/hide"] = { status: 500 };
  await open();
  fireEvent.click(screen.getByRole("button", { name: "Hide the picture for Paper Trains" }));
  await waitFor(() => expect(sent.at(-1)!.url).toBe("/api/hide"));
  expect(screen.getByRole("status").textContent).toMatch(/1 picture is hidden on this device only/);
  cleanup();

  await open();
  expect(pictures()).toEqual([]);
  cleanup();

  answers["/api/hide"] = { body: { hidden: ["steam-10"] } };
  await open();
  await waitFor(() => expect(screen.getByRole("status").textContent).toBe(""));
  expect(pictures()).toEqual([]);
  cleanup();
  sent = [];
  await open();
  expect(sent.map((one) => one.url)).not.toContain("/api/hide");
});

it("doesn't let one saved picture cover up another that failed", async () => {
  const other = game({
    id: "steam-11",
    pictureKey: "steam-11",
    title: "Harbour Lights",
    cover: "covers/11-0123456789abcdef.jpg",
    ends: NOW + 86400,
  });
  answers["/data/games.json"] = { body: gamesList({ giveaways: [game({ ends: NOW + 86400 }), other] }) };
  answers["/api/hide"] = { status: 500 };
  await open();
  fireEvent.click(screen.getByRole("button", { name: "Hide the picture for Paper Trains" }));
  await waitFor(() => expect(sent.at(-1)!.url).toBe("/api/hide"));
  answers["/api/hide"] = { body: { hidden: ["steam-11"] } };
  fireEvent.click(screen.getByRole("button", { name: "Hide the picture for Harbour Lights" }));
  await waitFor(() => expect(screen.getByRole("status").textContent).toMatch(/1 picture is hidden/));
  expect(pictures()).toEqual([]);
});

it("keeps another tab's unsaved choice, and sends it too", async () => {
  await open();
  localStorage.setItem("games-portal-unsaved", '["steam-99"]');
  fireEvent.click(screen.getByRole("button", { name: "Hide the picture for Paper Trains" }));
  await waitFor(() => expect(localStorage.getItem("games-portal-unsaved")).toBe('["steam-99"]'));
  sent = [];
  act(() => void document.dispatchEvent(new Event("visibilitychange")));
  await waitFor(() => expect(sent.map((one) => one.init.body)).toContain('{"key":"steam-99"}'));
  await waitFor(() => expect(localStorage.getItem("games-portal-unsaved")).toBe("[]"));
});

it("sends an unsaved choice again even when the browser won't store it", async () => {
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new Error("private window");
  });
  answers["/api/hide"] = { status: 500 };
  await open();
  fireEvent.click(screen.getByRole("button", { name: "Hide the picture for Paper Trains" }));
  await waitFor(() => expect(sent.at(-1)!.url).toBe("/api/hide"));
  answers["/api/hide"] = { body: { hidden: ["steam-10"] } };
  act(() => void document.dispatchEvent(new Event("visibilitychange")));
  await waitFor(() => expect(screen.getByRole("status").textContent).toBe(""));
  expect(pictures()).toEqual([]);
});

it("catches up with other devices when you come back to the page", async () => {
  await open();
  await waitFor(() => expect(pictures()).toHaveLength(1));
  answers["/api/hidden"] = { body: { hidden: ["steam-10"] } };
  act(() => void document.dispatchEvent(new Event("visibilitychange")));
  await waitFor(() => expect(pictures()).toEqual([]));
});

it("moves the keyboard to the button that takes Hide this's place", async () => {
  await open();
  fireEvent.click(screen.getByRole("button", { name: "Hide the picture for Paper Trains" }));
  expect(document.activeElement?.textContent).toBe("Allow again");
});

it("shows no pictures from a list nobody has updated for a week", async () => {
  answers["/data/games.json"] = {
    body: gamesList({ generated: NOW - 8 * 86400, giveaways: [game({ ends: NOW + 86400 })] }),
  };
  await open();
  expect(screen.getByRole("link", { name: "Paper Trains" })).toBeTruthy();
  expect(pictures()).toEqual([]);
});

it("lists hidden pictures in settings and can allow them again", async () => {
  answers["/api/hidden"] = { body: { hidden: ["steam-10", "steam-99"] } };
  await open("settings");
  const list = screen.getByRole("list");
  expect(within(list).getByText(/Paper Trains/)).toBeTruthy();
  expect(within(list).getByText(/Steam game 99/)).toBeTruthy();
  fireEvent.click(within(list).getAllByRole("button")[0]!);
  await waitFor(() => expect(within(list).queryByText(/Paper Trains/)).toBeNull());
});

it("can switch every picture off", async () => {
  await open("settings");
  fireEvent.click(screen.getByLabelText("Show pictures on this device"));
  window.location.hash = "now";
  await waitFor(() => expect(screen.getByRole("link", { name: "Paper Trains" })).toBeTruthy());
  expect(pictures()).toEqual([]);
});

it("swaps a picture that won't load for a tile", async () => {
  await open();
  await waitFor(() => expect(pictures()).toHaveLength(1));
  fireEvent.error(document.querySelector("img")!);
  expect(pictures()).toEqual([]);
  expect(document.querySelector(".tile")).toBeTruthy();
});

it("shows a tile when AWS no longer has the picture", async () => {
  answers[COVER] = { status: 404 };
  await open();
  await waitFor(() => expect(document.querySelector(".tile")).toBeTruthy());
  expect(pictures()).toEqual([]);
});

it("tries a failed picture again when you come back to the page", async () => {
  answers[COVER] = { status: 503 };
  await open();
  await waitFor(() => expect(document.querySelector(".tile")).toBeTruthy());
  delete answers[COVER];
  act(() => void document.dispatchEvent(new Event("visibilitychange")));
  await waitFor(() => expect(pictures()).toHaveLength(1));
});

it("doesn't fetch a picture that's hidden or still off screen", async () => {
  answers["/api/hidden"] = { body: { hidden: ["steam-10"] } };
  await open();
  expect(sent.map((one) => one.url)).not.toContain(COVER);
  cleanup();

  answers["/api/hidden"] = { body: { hidden: [] } };
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      observe = () => {};
      disconnect = () => {};
    },
  );
  await open();
  expect(sent.map((one) => one.url)).not.toContain(COVER);
  expect(screen.getByRole("button", { name: "Hide the picture for Paper Trains" })).toBeTruthy();
});

it("lets go of a picture's copy once it's hidden", async () => {
  await open();
  await waitFor(() => expect(pictures()).toHaveLength(1));
  fireEvent.click(screen.getByRole("button", { name: "Hide the picture for Paper Trains" }));
  expect(URL.revokeObjectURL).toHaveBeenCalledWith(`blob:${COVER}`);
});

describe("the login", () => {
  const signIn = (password: string) => {
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: password } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  };

  it("asks for nothing until there's a password", async () => {
    remember(null);
    await open();
    expect(screen.getByLabelText("Password")).toBeTruthy();
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(sent).toEqual([]);
  });

  it("refuses the wrong password and remembers the right one", async () => {
    remember(null);
    await open();
    for (const wrong of ["wrong", "wröng ✓"]) {
      signIn(wrong);
      await waitFor(() => expect(screen.getByRole("alert").textContent).toMatch(/isn’t right/));
    }
    expect(localStorage.getItem("games-portal-login")).toBeNull();
    signIn(" right ");
    await waitFor(() => expect(screen.getByRole("link", { name: "Paper Trains" })).toBeTruthy());
    expect(localStorage.getItem("games-portal-login")).toBe("right");
  });

  it("says so when AWS can't be reached, and keeps nothing", async () => {
    remember(null);
    await open();
    vi.stubGlobal("fetch", () => Promise.reject(new TypeError("offline")));
    signIn("right");
    await waitFor(() => expect(screen.getByRole("alert").textContent).toMatch(/couldn’t be reached/));
    expect(localStorage.getItem("games-portal-login")).toBeNull();
  });

  it("doesn't take a password that AWS couldn't check", async () => {
    remember(null);
    await open();
    vi.stubGlobal("fetch", async () => new Response("", { status: 503 }));
    signIn("wrong");
    await waitFor(() => expect(screen.getByRole("alert").textContent).toMatch(/had a problem/));
    expect(localStorage.getItem("games-portal-login")).toBeNull();
  });

  it("follows other tabs when they sign out or in", async () => {
    await open();
    const elsewhere = (key: string | null) => act(() => void window.dispatchEvent(new StorageEvent("storage", { key })));
    localStorage.removeItem("games-portal-login");
    elsewhere("games-portal-login");
    expect(screen.getByLabelText("Password")).toBeTruthy();
    localStorage.setItem("games-portal-login", "right");
    elsewhere("games-portal-login");
    await waitFor(() => expect(screen.getByRole("link", { name: "Paper Trains" })).toBeTruthy());
  });

  it("uses a newer password from another tab instead of forgetting it", async () => {
    remember("old");
    localStorage.setItem("games-portal-login", "right");
    await open();
    expect(localStorage.getItem("games-portal-login")).toBe("right");
    expect(screen.queryByLabelText("Password")).toBeNull();
    act(() => void document.dispatchEvent(new Event("visibilitychange")));
    await waitFor(() => expect(screen.getByRole("link", { name: "Paper Trains" })).toBeTruthy());
  });

  it("comes back when the password has been changed", async () => {
    remember("old");
    await open();
    await waitFor(() => expect(screen.getByLabelText("Password")).toBeTruthy());
    expect(localStorage.getItem("games-portal-login")).toBeNull();
  });

  it("comes back after signing out", async () => {
    await open("settings");
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    expect(screen.getByLabelText("Password")).toBeTruthy();
    expect(localStorage.getItem("games-portal-login")).toBeNull();
  });
});

it("explains a plain tile", async () => {
  answers["/data/games.json"] = {
    body: gamesList({ giveaways: [game({ cover: null, tileReason: "mature", ends: NOW + 86400 })] }),
  };
  await open();
  expect(screen.getByText("Mature content, so no picture")).toBeTruthy();
});

it("drops an offer the moment it ends, even from an old list", async () => {
  answers["/data/games.json"] = {
    body: gamesList({ generated: NOW - 3 * 86400, giveaways: [game({ ends: NOW - 60 })] }),
  };
  await open();
  expect(screen.queryByRole("link", { name: "Paper Trains" })).toBeNull();
  expect(screen.getByText(/more than a day old/)).toBeTruthy();
});

it("says when a store couldn't be reached", async () => {
  answers["/data/games.json"] = {
    body: gamesList({ sources: [{ id: "epic", label: "Epic", ok: false, updated: 0 }] }),
  };
  await open();
  expect(screen.getByText(/Epic couldn’t be reached/)).toBeTruthy();
});

it("shows official ratings with their reasons, and links to the fuller guides", async () => {
  answers["/data/games.json"] = {
    body: gamesList({
      giveaways: [
        game({ ratings: [{ board: "New Zealand", rating: "R13", reasons: ["Violence", "Horror"] }] }),
      ],
    }),
  };
  await open();
  expect(screen.getByText("R13")).toBeTruthy();
  expect(screen.getByText("Violence, Horror")).toBeTruthy();
  for (const name of ["IMDb", "Common Sense Media", "ESRB", "NZ Classification Office"]) {
    expect(screen.getByRole("link", { name, hidden: true })).toBeTruthy();
  }
});

it("filters new games, and remembers the choice", async () => {
  answers["/data/games.json"] = {
    body: gamesList({
      newOnSteam: [game(), game({ id: "steam-11", pictureKey: "steam-11", title: "Online Only", singlePlayer: false })],
    }),
  };
  await open("new");
  expect(screen.getByText("1 of 2 new free games")).toBeTruthy();
  fireEvent.click(screen.getByLabelText("Single-player"));
  expect(screen.getByRole("link", { name: "Online Only" })).toBeTruthy();
  cleanup();
  await open("new");
  expect(screen.getByText("2 of 2 new free games")).toBeTruthy();
});

it("explains what's wrong with the library", async () => {
  answers["/data/library.json"] = {
    body: libraryList({ message: "Your profile's game details are private.", pending: 12 }),
  };
  await open("mine");
  expect(screen.getByText("Your profile's game details are private.")).toBeTruthy();
  expect(screen.getByText(/12 more games/)).toBeTruthy();
});

it("copes before the first collection and when a list is broken", async () => {
  answers["/data/games.json"] = { status: 404 };
  await open();
  expect(screen.getByText(/Nothing has been collected yet/)).toBeTruthy();
  cleanup();
  answers["/data/games.json"] = { status: 500 };
  await open();
  expect(screen.getByText(/couldn’t be loaded/)).toBeTruthy();
});

it("puts owned games in order", () => {
  const games = [
    owned({ title: "B", unlocked: 1, total: 10, lastPlayed: 3 }),
    owned({ title: "C", unlocked: 9, total: 10, lastPlayed: 1 }),
    owned({ title: "A", unlocked: 0, total: 5, lastPlayed: 2 }),
  ];
  const titles = (order: Parameters<typeof inOrder>[1]) => inOrder(games, order).map((one) => one.title).join("");
  expect([titles("closest"), titles("recent"), titles("name")]).toEqual(["CBA", "BAC", "ABC"]);
});
