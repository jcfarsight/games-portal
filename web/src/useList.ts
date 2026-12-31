import { useEffect, useState } from "react";

export type Loaded<T> = { state: "loading" } | { state: "failed" } | { state: "ready"; list: T | null };

/** Reads a list now, and again on each later visit. */
export function useList<T>(get: () => Promise<T | null>, visit: number): Loaded<T> {
  const [loaded, setLoaded] = useState<Loaded<T>>({ state: "loading" });
  useEffect(() => {
    get().then(
      (list) => setLoaded({ state: "ready", list }),
      () => setLoaded((current) => (current.state === "ready" ? current : { state: "failed" })),
    );
  }, [get, visit]);
  return loaded;
}
