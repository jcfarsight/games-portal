import { useEffect, useRef, useState } from "react";
import { getCover } from "./data";

/**
 * Fetches a cover once it's nearly on screen. Covers need the login, which an ordinary
 * <img> address can't send.
 */
export function useCover(path: string | null) {
  const frame = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(false);
  const [cover, setCover] = useState<{ path: string; address: string | null } | null>(null);
  const waiting = path !== null && !near;

  useEffect(() => {
    if (!waiting || !frame.current) return;
    const observer = new IntersectionObserver(
      (entries) => entries.some((entry) => entry.isIntersecting) && setNear(true),
      { rootMargin: "400px" },
    );
    observer.observe(frame.current);
    return () => observer.disconnect();
  }, [waiting]);

  useEffect(() => {
    if (path === null || !near) return;
    const stop = new AbortController();
    let address: string | null = null;
    getCover(path, stop.signal).then(
      (picture) => {
        if (stop.signal.aborted) return;
        address = URL.createObjectURL(picture);
        setCover({ path, address });
      },
      () => !stop.signal.aborted && setCover({ path, address: null }),
    );
    return () => {
      stop.abort();
      if (address) URL.revokeObjectURL(address);
      setCover(null);
    };
  }, [path, near]);

  const current = cover?.path === path ? cover : null;
  return {
    frame,
    address: current?.address ?? null,
    failed: current !== null && current.address === null,
    fail: () => path !== null && setCover({ path, address: null }),
  };
}
