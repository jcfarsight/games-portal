import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { remember } from "./aws";
import type { Flags } from "./data";
import type { Finding } from "./research";
import { achievement, leftInGame, libraryList, NOW, owned } from "./samples";

vi.mock("../aws.json", () => ({ address: "https://aws.test", default: { address: "https://aws.test" } }));

type Answers = Record<string, { status?: number; body?: unknown }>;
let answers: Answers;
let sent: { url: string; init: RequestInit }[];
let files: Blob[];

beforeEach(() => {
  localStorage.clear();
  remember("right");
  window.location.hash = "mine";
  sent = [];
  files = [];
  URL.createObjectURL = (file) => `blob:${files.push(file as Blob)}`;
  URL.revokeObjectURL = vi.fn();
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  answers = {
    "/data/library.json": { body: libraryList({ games: [owned({ cover: null })] }) },
    "/data/left/10.json": { body: leftInGame() },
    "/data/left.json": { body: flags({ left: ["ACH_1"] }) },
    "/api/hidden": { body: { hidden: [] } },
    "/api/research": { body: { games: 1 } },
  };
  vi.stubGlobal("fetch", async (address: string, init: RequestInit = {}) => {
    const url = address.slice("https://aws.test".length);
    sent.push({ url, init });
    const { status = 200, body } = answers[url] ?? { status: 404 };
    return new Response(JSON.stringify(body ?? {}), { status });
  });
});

afterEach(cleanup);

/** What the collector notes about game 10. */
const flags = (changes: Partial<Flags>, pending = 0) => ({
  version: 1,
  generated: NOW,
  pending,
  games: { 10: { left: [], nobody: [], addon: [], ...changes } },
});

const cardLabels = () => [...document.querySelectorAll(".card .labels .label")].map((label) => label.textContent);

const asked = (url: string) => sent.filter((one) => one.url === url).length;

async function open() {
  render(<App />);
  await screen.findByRole("link", { name: "Paper Trains" });
  await act(async () => {});
}

/** jsdom doesn't open these itself when they're pressed. */
async function turn(name: string, open: boolean) {
  const box = screen.getByText(name).closest("details")!;
  await act(async () => {
    box.open = open;
    fireEvent(box, new Event("toggle"));
  });
  return box;
}
const unfold = (name: string) => turn(name, true);
const fold = (name: string) => turn(name, false);

function research(found: Partial<Finding>) {
  answers["/data/research.json"] = {
    body: { version: 1, games: { 10: { ACH_1: { checked: "2027-01-31", ...found } } } },
  };
}

it("asks for what's left only when you open it", async () => {
  await open();
  expect(asked("/data/left/10.json")).toBe(0);
  const box = await unfold("What’s left");
  expect(asked("/data/left/10.json")).toBe(1);
  expect(box.textContent).toContain("Last Train");
  expect(box.textContent).toContain("Reach the end of the line.");
  expect(box.textContent).toContain("12.3% of players have it");
});

it("says when nobody has looked something up, instead of calling it fine", async () => {
  await open();
  const box = await unfold("What’s left");
  expect(box.textContent).toContain("Nobody has looked up hints, faults or DLC for this one yet.");
  expect(box.textContent).not.toMatch(/broken|need.* a? ?DLC/i);
  expect(screen.getByRole("link", { name: "Search the discussions" }).getAttribute("href")).toBe(
    "https://steamcommunity.com/app/10/discussions/search/?q=Last%20Train%20achievement",
  );
});

it("only says 'may' about what Steam's numbers and words suggest", async () => {
  const addon = { appid: 900, name: "Night Mail" };
  answers["/data/left/10.json"] = { body: leftInGame({ left: [achievement({ share: 0, nobody: true, addon })] }) };
  await open();
  const box = await unfold("What’s left");
  expect(box.textContent).toContain("Fewer than 0.1% of players");
  expect([...box.querySelectorAll(".label")].map((label) => label.textContent)).toEqual([
    "May be broken",
    "May need DLC",
  ]);
  expect(screen.getByRole("link", { name: "Night Mail" }).getAttribute("href")).toBe(
    "https://store.steampowered.com/app/900/",
  );
});

it("shows what was found out, with its reason, sources and date", async () => {
  research({
    hint: "Wait at the end of the coast line.",
    broken: "yes",
    why: "The developer said in 2024 that it can't be earned any more.",
    addon: { name: "Night Mail" },
    sources: [
      { title: "A thread", url: "https://www.example.com/thread" },
      { title: "Bad", url: "javascript:alert(1)" },
    ],
  });
  await open();
  const box = await unfold("What’s left");
  for (const words of ["coast line", "can't be earned any more", "31 Jan 2027", "(example.com)"]) {
    expect(box.textContent).toContain(words);
  }
  expect([...box.querySelectorAll(".label")].map((label) => label.textContent)).toEqual(["Broken", "Needs DLC"]);
  expect(screen.getByRole("link", { name: "A thread" })).toBeTruthy();
  expect(screen.queryByText("Bad")).toBeNull();
});

it("lets research clear what the numbers suggested", async () => {
  const addon = { appid: 900, name: "Night Mail" };
  answers["/data/left/10.json"] = { body: leftInGame({ left: [achievement({ share: 0, nobody: true, addon })] }) };
  research({ broken: "no", addon: null });
  await open();
  const box = await unfold("What’s left");
  expect(box.querySelectorAll(".label")).toHaveLength(0);
  expect(box.textContent).toContain("No sign that it’s broken.");
  expect(box.textContent).toContain("Doesn’t seem to need a DLC.");
});

it("says what was looked for and not found", async () => {
  research({});
  await open();
  const box = await unfold("What’s left");
  expect(box.textContent).toContain("Nothing found on whether it works.");
  expect(box.textContent).toContain("Nothing found on whether it needs a DLC.");
});

it("doesn't say there's nothing to look up when the lists can't be read", async () => {
  answers["/data/left.json"] = { status: 500 };
  await open();
  fireEvent.click(screen.getByRole("button", { name: "Download the list" }));
  await screen.findByText("That didn’t work. Try again in a minute.");
});

it("doesn't say nobody has looked when the research can't be read", async () => {
  answers["/data/research.json"] = { status: 500 };
  await open();
  const box = await unfold("What’s left");
  expect(box.textContent).toContain("couldn’t be loaded");
  expect(box.textContent).not.toContain("Nobody has looked");
  fireEvent.click(screen.getByRole("button", { name: "Download the list" }));
  await screen.findByText("That didn’t work. Try again in a minute.");
  expect(files).toEqual([]);
});

it("reads an open list again when you come back to the page", async () => {
  await open();
  const box = await unfold("What’s left");
  answers["/data/left/10.json"] = { body: leftInGame({ left: [achievement({ name: "Newer" })] }) };
  act(() => void document.dispatchEvent(new Event("visibilitychange")));
  await waitFor(() => expect(box.textContent).toContain("Newer"));
});

it("shows words from Steam and the research as plain text", async () => {
  const markup = "<img src=x onerror=alert(1)>";
  answers["/data/left/10.json"] = {
    body: leftInGame({ left: [achievement({ name: markup })], guides: [{ id: "7&x=1", title: markup }] }),
  };
  research({ hint: markup });
  await open();
  const box = await unfold("What’s left");
  expect(box.querySelectorAll("img")).toHaveLength(0);
  expect(box.textContent!.split(markup)).toHaveLength(4);
  expect(screen.getByRole("link", { name: markup }).getAttribute("href")).toContain("?id=7%26x%3D1");
});

it("holds back only the words, and not the labels", async () => {
  answers["/data/left/10.json"] = {
    body: leftInGame({ left: [achievement({ covered: true, name: "", description: "", share: 0, nobody: true })] }),
  };
  await open();
  const box = await unfold("What’s left");
  expect(box.textContent).toContain("Name not shown");
  expect(box.textContent).toContain("May be broken");
});

it.each([
  [404, /Not collected yet/],
  [500, /couldn’t be loaded/],
])("says so when the list isn't there (%i), and tries again when it's opened again", async (status, words) => {
  answers["/data/left/10.json"] = { status };
  await open();
  expect((await unfold("What’s left")).textContent).toMatch(words);
  answers["/data/left/10.json"] = { body: leftInGame() };
  await fold("What’s left");
  expect((await unfold("What’s left")).textContent).toContain("Last Train");
});

it("puts the counts on the closed card, and leaves out what you've earned", async () => {
  answers["/data/left.json"] = {
    body: flags({ left: ["A", "B", "C"], nobody: ["A", "B", "HELD_BACK"], addon: ["B", "C"] }, 3),
  };
  const day = { checked: "2027-01-31" };
  answers["/data/research.json"] = {
    body: {
      version: 1,
      games: { 10: { A: { ...day, broken: "yes" }, C: { ...day, addon: { name: "X" } }, EARNED: { ...day, broken: "yes" } } },
    },
  };
  await open();
  expect(cardLabels()).toEqual(["1 broken", "2 may be broken", "1 needs DLC", "1 may need DLC"]);
  expect(screen.getByText(/What’s left in 3 of these games/)).toBeTruthy();
});

it("makes a list of what still needs looking up", async () => {
  answers["/data/library.json"] = {
    body: libraryList({
      games: [owned({ cover: null }), owned({ id: "steam-11", pictureKey: "steam-11", title: "Harbour", cover: null })],
    }),
  };
  answers["/data/left/10.json"] = {
    body: leftInGame({
      left: [achievement(), achievement({ id: "ACH_2", name: "Second" }), achievement({ id: "X", covered: true })],
      guides: [{ id: "70", title: "All of them" }],
    }),
  };
  answers["/data/left.json"] = { body: flags({ left: ["ACH_1", "ACH_2"], nobody: ["X"] }) };
  research({ broken: "no" });
  await open();
  fireEvent.click(screen.getByRole("button", { name: "Download the list" }));
  await screen.findByText(/has 1 game in it/);
  expect(JSON.parse(await files[0]!.text())).toEqual({
    version: 1,
    wanted: [
      {
        appid: 10,
        title: "Paper Trains",
        guides: [
          { id: "70", title: "All of them", url: "https://steamcommunity.com/sharedfiles/filedetails/?id=70" },
        ],
        achievements: [{ id: "ACH_2", name: "Second", description: "Reach the end of the line.", share: 12.3 }],
      },
    ],
  });
});

it("has nothing to download when everything has been looked up, and doesn't go through every game", async () => {
  research({ broken: "no" });
  await open();
  fireEvent.click(screen.getByRole("button", { name: "Download the list" }));
  await screen.findByText(/nothing here to look up/);
  expect([files, asked("/data/left/10.json")]).toEqual([[], 0]);
});

it("asks for no more than 20 games at once", async () => {
  const numbers = Array.from({ length: 25 }, (_, n) => n + 100);
  answers["/data/library.json"] = {
    body: libraryList({
      games: [
        owned({ cover: null }),
        ...numbers.map((n) => owned({ id: `steam-${n}`, pictureKey: `steam-${n}`, title: `Z ${n}`, cover: null })),
      ],
    }),
  };
  const one = { left: ["ACH_1"], nobody: [], addon: [] };
  answers["/data/left.json"] = {
    body: { version: 1, generated: NOW, pending: 0, games: Object.fromEntries(numbers.map((n) => [n, one])) },
  };
  for (const n of numbers) answers[`/data/left/${n}.json`] = { body: leftInGame() };
  await open();
  fireEvent.click(screen.getByRole("button", { name: "Download the list" }));
  await screen.findByText(/has 20 games in it/);
});

const pick = (text: string) =>
  fireEvent.change(screen.getByLabelText("Add the answers"), {
    target: { files: [new File([text], "answers.json", { type: "application/json" })] },
  });

it("adds answers to the ones already saved, and shows them", async () => {
  research({ broken: "no" });
  await open();
  const found = { checked: "2027-02-01", broken: "maybe", why: "Two players say so." };
  pick(JSON.stringify({ version: 1, games: { 10: { ACH_2: found }, 11: { A: found } } }));
  await screen.findByText("Added what was found for 2 games.");
  const post = sent.find((one) => one.url === "/api/research")!;
  expect(JSON.parse(post.init.body as string)).toEqual({
    games: { 10: { ACH_1: { checked: "2027-01-31", broken: "no" }, ACH_2: found }, 11: { A: found } },
  });
  await waitFor(() => expect(asked("/data/research.json")).toBe(3));
});

it("changes the labels as soon as the answers are in", async () => {
  answers["/data/left.json"] = { body: flags({ left: ["ACH_1"], nobody: ["ACH_1"] }) };
  await open();
  expect(cardLabels()).toEqual(["1 may be broken"]);
  research({ broken: "no" });
  pick('{"version":1,"games":{"10":{"ACH_1":{"checked":"2027-01-31","broken":"no"}}}}');
  await waitFor(() => expect(cardLabels()).toEqual([]));
});

it("sends nothing when what's already saved can't be read", async () => {
  await open();
  answers["/data/research.json"] = { status: 500 };
  pick('{"version":1,"games":{"10":{}}}');
  await screen.findByText("That didn’t work. Try again in a minute.");
  expect(asked("/api/research")).toBe(0);
});

it.each(["not json", "[]", "null", '{"games":null}', '{"games":{}}', '{"games":[]}', '{"games":{"10":[]}}'])("explains a file that isn't answers (%s)", async (text) => {
  await open();
  pick(text);
  await screen.findByText("That file isn’t a list of answers.");
  expect(asked("/api/research")).toBe(0);
});

it("passes on what AWS found wrong with a file", async () => {
  answers["/api/research"] = { status: 400, body: { error: "Game 10, A needs the day it was checked." } };
  await open();
  pick('{"version":1,"games":{"10":{"A":{}}}}');
  await screen.findByText("Game 10, A needs the day it was checked.");
});
