import { useState } from "react";
import type { LeftList, OwnedGame } from "./data";
import { addResearch, gamesToResearch, Problem, type Research } from "./research";
import type { Loaded } from "./useList";

interface Props {
  /** The games in the order they're shown, because the first ones get looked up first. */
  games: OwnedGame[];
  left: Loaded<LeftList>;
  research: Loaded<Research>;
  added: () => void;
}

function save(value: unknown, name: string) {
  const address = URL.createObjectURL(new Blob([JSON.stringify(value, null, 1)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = address;
  link.download = name;
  link.click();
  // Some browsers only start reading the file after the click has been dealt with.
  window.setTimeout(() => URL.revokeObjectURL(address), 60_000);
}

/** The way out for what needs looking up, and the way back in for the answers. */
export function ResearchPanel({ games, left, research, added }: Props) {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const attempt = async (work: () => Promise<string>) => {
    setBusy(true);
    setMessage("");
    try {
      setMessage(await work());
    } catch (error) {
      setMessage(error instanceof Problem ? error.message : "That didn’t work. Try again in a minute.");
    }
    setBusy(false);
  };

  const list = () =>
    attempt(async () => {
      // Without both, the list would leave games out, or ask for what's been looked up already.
      if (left.state !== "ready" || research.state !== "ready") throw new Error("a list hasn't been read");
      const wanted = await gamesToResearch(games, left.list, research.list);
      if (wanted.length === 0) return "There’s nothing here to look up, or it hasn’t been collected yet.";
      save({ version: 1, wanted }, "achievements-to-look-up.json");
      return `The file has ${wanted.length} ${wanted.length === 1 ? "game" : "games"} in it. Send it to Claude.`;
    });

  const add = (file: File) =>
    attempt(async () => {
      const count = await addResearch(file);
      added();
      return `Added what was found for ${count} ${count === 1 ? "game" : "games"}.`;
    });

  return (
    <details className="guide research">
      <summary>Hints, broken achievements and DLC</summary>
      <p>
        Steam doesn’t say which achievements are broken or need a DLC, so those are looked up in guides and discussions.
        Download the list, which covers the first games shown below that need it, and send it to Claude. Then add the
        file you get back.
      </p>
      <p className="filters">
        <button type="button" disabled={busy} onClick={list}>
          Download the list
        </button>
        <label>
          Add the answers{" "}
          <input
            type="file"
            accept=".json,application/json"
            disabled={busy}
            onChange={(event) => {
              const file = event.target.files?.[0];
              // Forgotten straight away, so that the same file can be picked again.
              event.target.value = "";
              if (file) add(file);
            }}
          />
        </label>
      </p>
      <p role="status">{message}</p>
    </details>
  );
}
