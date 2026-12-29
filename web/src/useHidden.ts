import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { getHidden, loadUnsaved, noteUnsaved, setHidden } from "./hidden";

const without = (keys: ReadonlySet<string>, key: string) => new Set([...keys].filter((one) => one !== key));

/**
 * The hidden pictures, from AWS and from this page together.
 *
 * A picture you hide here stays hidden here whatever AWS answers. If AWS can't be told,
 * the choice is kept on this device and sent again the next time you come back.
 */
export function useHidden(visit: number) {
  const [saved, setSaved] = useState<ReadonlySet<string> | null>(null);
  const [unreadable, setUnreadable] = useState(false);
  const [mine, setMine] = useState<ReadonlySet<string>>(loadUnsaved);
  const [unsaved, setUnsaved] = useState<ReadonlySet<string>>(loadUnsaved);
  const [message, setMessage] = useState("");

  const waiting = useRef(unsaved);
  waiting.current = unsaved;

  const send = useCallback((key: string) => {
    setHidden(key, true).then(
      () => {
        noteUnsaved(key, false);
        setUnsaved((current) => without(current, key));
      },
      () => {},
    );
  }, []);

  useEffect(() => {
    getHidden().then(
      (keys) => {
        setSaved(keys);
        setUnreadable(false);
      },
      () => setUnreadable(true),
    );
    // This page's own, plus any from another tab.
    const all = new Set([...waiting.current, ...loadUnsaved()]);
    setMine((current) => new Set([...current, ...all]));
    setUnsaved(all);
    all.forEach(send);
  }, [visit, send]);

  const hide = useCallback(
    (key: string) => {
      setMine((current) => new Set([...current, key]));
      setUnsaved((current) => new Set([...current, key]));
      setMessage("");
      noteUnsaved(key, true);
      send(key);
    },
    [send],
  );

  const show = useCallback((key: string) => {
    setHidden(key, false).then(
      () => {
        noteUnsaved(key, false);
        setSaved((current) => current && without(current, key));
        setMine((current) => without(current, key));
        setUnsaved((current) => without(current, key));
        setMessage("That picture can come back after the next update, if it still passes the checks.");
      },
      () => setMessage("That couldn’t be saved, so the picture is still hidden."),
    );
  }, []);

  const hidden = useMemo(() => saved && new Set([...saved, ...mine]), [saved, mine]);

  let notice = message;
  if (hidden === null && unreadable) {
    notice = "The list of pictures you’ve hidden couldn’t be read, so no pictures are shown. Reload to try again.";
  }
  return { hidden, hide, show, notice, unsaved: unsaved.size };
}
