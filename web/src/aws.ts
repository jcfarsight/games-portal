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

function tell(next: string | null) {
  password = next;
  watchers.forEach((watcher) => watcher());
}

// Signing in or out in one tab does the same in the others.
window.addEventListener("storage", (event) => {
  if (event.key === NAME || event.key === null) tell(read());
});

/** Remembers the password on this device, or forgets it. */
export function remember(next: string | null): void {
  try {
    if (next === null) localStorage.removeItem(NAME);
    else localStorage.setItem(NAME, next);
  } catch {
    // Private windows can refuse to save. The login still works until you leave.
  }
  tell(next);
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
  if (answer.status === 401 && login === password) {
    // Another tab may have saved a newer password already.
    const saved = read();
    if (saved === null || saved === login) remember(null);
    else tell(saved);
  }
  if (answer.status === 401 && password !== null && password !== login) return askAws(path, init);
  return answer;
}

async function hash(text: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

/** Send AWS something to save. */
export async function tellAws(path: string, value: unknown): Promise<Response> {
  const body = JSON.stringify(value);
  return askAws(path, {
    method: "POST",
    // CloudFront needs the hash to pass a request with a body on to AWS Lambda.
    headers: { "content-type": "application/json", "x-amz-content-sha256": await hash(body) },
    body,
  });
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
  if (!answer.ok) return "AWS had a problem. Try again in a minute.";
  remember(login);
  return "";
}
