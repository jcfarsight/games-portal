/** Everything the page asks AWS for goes through here, with the login. */

import { useSyncExternalStore } from "react";
import { address } from "../aws.json";

const USER = "games";
const NAME = "games-portal-login";

function read(): string | null {
  try {
    return localStorage.getItem(NAME);
  } catch {
    return null;
  }
}

let password = read();
const watchers = new Set<() => void>();

/** Remembers the password on this device, or forgets it. */
export function remember(next: string | null): void {
  password = next;
  try {
    if (next === null) localStorage.removeItem(NAME);
    else localStorage.setItem(NAME, next);
  } catch {
    // Private windows can refuse to save. The login still works until you leave.
  }
  watchers.forEach((watcher) => watcher());
}

export function useSignedIn(): boolean {
  return useSyncExternalStore(
    (watcher) => {
      watchers.add(watcher);
      return () => watchers.delete(watcher);
    },
    () => password !== null,
  );
}

function send(path: string, login: string, init: RequestInit = {}): Promise<Response> {
  const bytes = new TextEncoder().encode(`${USER}:${login}`);
  return fetch(address + path, {
    ...init,
    headers: { ...init.headers, authorization: `Basic ${btoa(String.fromCharCode(...bytes))}` },
    credentials: "omit",
    redirect: "error",
  });
}

/** Ask AWS for something. When the password has stopped working, the login comes back. */
export async function askAws(path: string, init?: RequestInit): Promise<Response> {
  const login = password;
  if (login === null) throw new Error("not signed in");
  const answer = await send(path, login, init);
  if (answer.status === 401 && login === password) remember(null);
  return answer;
}

/** Tries a password, and says what's wrong with it. An empty answer means it worked. */
export async function signIn(login: string): Promise<string> {
  let answer: Response;
  try {
    answer = await send("/api/hidden", login, { cache: "no-store" });
  } catch {
    return "AWS couldn’t be reached. Check your connection and try again.";
  }
  if (answer.status === 401) return "That password isn’t right.";
  remember(login);
  return "";
}
