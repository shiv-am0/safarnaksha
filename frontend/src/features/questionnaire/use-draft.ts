"use client";

import { useEffect, useReducer, useState } from "react";

import { saveDraft, type Draft } from "./draft";
import { draftReducer, type DraftAction } from "./draft-reducer";

const reduce = (draft: Draft, action: DraftAction) =>
  draftReducer(draft, action);

/**
 * Draft state with autosave: every change is written to localStorage right away.
 * Only used in client-only components, so `init` may read localStorage directly.
 */
export function useDraft(init: () => Draft) {
  const [draft, dispatch] = useReducer(reduce, undefined, init);
  // Checked once: if the browser refuses storage, say so instead of pretending to save.
  const [storageWorks] = useState(() => saveDraft(window.localStorage, draft));

  useEffect(() => {
    saveDraft(window.localStorage, draft);
  }, [draft]);

  return { draft, dispatch, storageWorks };
}
