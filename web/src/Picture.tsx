import { useEffect, useRef, useState } from "react";
import { coverAddress, type Game } from "./data";
import { usePictures } from "./pictures";
import { TILE_WORDS, tileHue } from "./words";

/** A checked cover with a Hide button, or a plain tile with the game's name. */
export function Picture({ game }: { game: Game }) {
  const pictures = usePictures();
  const [broken, setBroken] = useState<string | null>(null);
  const allowAgain = useRef<HTMLButtonElement>(null);
  const [justHidden, setJustHidden] = useState(false);
  const address = coverAddress(game, pictures);

  // The button that was pressed has gone, so keyboards carry on from the one in its place.
  useEffect(() => {
    if (justHidden) allowAgain.current?.focus();
  }, [justHidden]);

  if (address && broken !== address) {
    return (
      <div className="picture">
        <img src={address} alt="" loading="lazy" onError={() => setBroken(address)} />
        <button
          type="button"
          className="hide"
          aria-label={`Hide the picture for ${game.title}`}
          onClick={() => {
            setJustHidden(true);
            pictures.hide(game.pictureKey);
          }}
        >
          Hide this
        </button>
      </div>
    );
  }

  const hiddenByYou = pictures.hidden?.has(game.pictureKey) ?? false;
  const reason = hiddenByYou ? "hidden" : game.tileReason;
  return (
    <div className="picture tile" style={{ "--hue": tileHue(game.title) } as React.CSSProperties}>
      <span className="tile-title" aria-hidden="true">
        {game.title}
      </span>
      {reason && <span className="tile-reason">{TILE_WORDS[reason]}</span>}
      {hiddenByYou && (
        <button
          type="button"
          className="hide"
          ref={allowAgain}
          aria-label={`Allow the picture for ${game.title} again`}
          onClick={() => {
            setJustHidden(false);
            pictures.show(game.pictureKey);
          }}
        >
          Allow again
        </button>
      )}
    </div>
  );
}
