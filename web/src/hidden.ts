/** The list of pictures you've hidden. It's kept in AWS, so every device agrees. */

import { askAws, tellAws } from "./aws";

async function readList(answer: Response): Promise<Set<string>> {
  if (!answer.ok) throw new Error(`the hidden list answered ${answer.status}`);
  const { hidden } = (await answer.json()) as { hidden?: unknown };
  if (!Array.isArray(hidden) || !hidden.every((key) => typeof key === "string")) {
    throw new Error("the hidden list couldn't be read");
  }
  return new Set(hidden);
}

export async function getHidden(): Promise<Set<string>> {
  return readList(await askAws("/api/hidden", { cache: "no-store" }));
}

const UNSAVED = "games-portal-unsaved";

/** Pictures hidden on this device that AWS hasn't been told about yet. */
export function loadUnsaved(): Set<string> {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(UNSAVED) ?? "[]");
    return new Set(Array.isArray(saved) ? saved.filter((key) => typeof key === "string") : []);
  } catch {
    return new Set();
  }
}

/** Changes one entry and keeps the rest, because another tab may have added to the list. */
export function noteUnsaved(key: string, unsaved: boolean): void {
  try {
    const keys = loadUnsaved();
    if (unsaved) keys.add(key);
    else keys.delete(key);
    localStorage.setItem(UNSAVED, JSON.stringify([...keys]));
  } catch {
    // Private windows can refuse to save. The picture still stays hidden until you leave.
  }
}

export async function setHidden(key: string, hide: boolean): Promise<Set<string>> {
  return readList(await tellAws(hide ? "/api/hide" : "/api/show", { key }));
}
