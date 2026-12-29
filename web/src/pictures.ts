import { createContext, useContext } from "react";

/** What every picture on the page needs to know before it may appear. */
export interface Pictures {
  pictures: boolean;
  hidden: ReadonlySet<string> | null;
  hide: (key: string) => void;
  show: (key: string) => void;
}

export const PicturesContext = createContext<Pictures>({
  pictures: false,
  hidden: null,
  hide: () => {},
  show: () => {},
});

export const usePictures = () => useContext(PicturesContext);
