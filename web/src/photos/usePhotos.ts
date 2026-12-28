import { useEffect, useRef, useState } from 'react';
import { prepared } from './photo.ts';
import type { PagePhoto } from './photo.ts';

const mostPhotos = 20;
const tooMany = `Suro takes at most ${mostPhotos} photos. It left out the others.`;

export interface Photos {
  list: Array<PagePhoto>;
  /** The browser still fixes and checks photos. */
  preparing: boolean;
  /** Why some of the chosen files are not in the list. */
  problem: string | null;
  add: (files: Array<File>) => Promise<void>;
  replace: (id: string, file: File) => Promise<void>;
  remove: (id: string) => void;
  /** Moves a photo one place, to an earlier (-1) or a later (1) page. */
  move: (id: string, by: -1 | 1) => void;
  clear: () => void;
}

function release(photos: Array<PagePhoto>) {
  for (const photo of photos) {
    URL.revokeObjectURL(photo.url);
  }
}

/** The photos that the learner chose, in the order of the pages. */
export function usePhotos(): Photos {
  const [list, setList] = useState<Array<PagePhoto>>([]);
  const [preparing, setPreparing] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  // The list now, for a photo that is ready late.
  const latest = useRef(list);
  // Each clear starts a new round. A photo of an earlier round is dropped.
  const round = useRef(0);

  useEffect(
    () => () => {
      round.current += 1;
      release(latest.current);
    },
    [],
  );

  function show(next: Array<PagePhoto>) {
    latest.current = next;
    setList(next);
  }

  async function prepare(files: Array<File>, place: (ready: Array<PagePhoto>) => void) {
    const mine = round.current;
    setPreparing(true);
    const ready: Array<PagePhoto> = [];
    const broken: Array<string> = [];
    // One at a time, because an open photo of a phone needs about 50 MB.
    for (const file of files) {
      try {
        ready.push(await prepared(file));
      } catch {
        broken.push(file.name);
      }
    }
    if (mine !== round.current) {
      release(ready);
      return;
    }
    place(ready);
    setPreparing(false);
    if (broken.length > 0) {
      const names = new Intl.ListFormat('en').format(broken);
      setProblem(`Suro cannot open ${names}. Use a JPG, PNG, or WebP photo.`);
    }
  }

  return {
    list,
    preparing,
    problem,
    async add(files) {
      const room = mostPhotos - latest.current.length;
      setProblem(files.length > room ? tooMany : null);
      await prepare(files.slice(0, room), (ready) => show([...latest.current, ...ready]));
    },
    async replace(id, file) {
      setProblem(null);
      await prepare([file], ([ready]) => {
        if (ready !== undefined) {
          release(latest.current.filter((photo) => photo.id === id));
          show(latest.current.map((photo) => (photo.id === id ? ready : photo)));
        }
      });
    },
    remove(id) {
      release(latest.current.filter((photo) => photo.id === id));
      setProblem(null);
      show(latest.current.filter((photo) => photo.id !== id));
    },
    move(id, by) {
      const from = latest.current.findIndex((photo) => photo.id === id);
      const next = [...latest.current];
      next.splice(from + by, 0, ...next.splice(from, 1));
      show(next);
    },
    clear() {
      round.current += 1;
      release(latest.current);
      setPreparing(false);
      setProblem(null);
      show([]);
    },
  };
}
