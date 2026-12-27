"use client";

import { createContext, useContext, useEffect, useId } from "react";

type PendingInputs = { set: (key: string, text: string) => void };

const PendingInputContext = createContext<PendingInputs | null>(null);

export const PendingInputProvider = PendingInputContext.Provider;

/**
 * Tells the wizard that something is typed in an "Add" form of the step but not added yet, so that it can warn
 * before the text is lost by a change of step.
 */
export function usePendingInput(text: string) {
  const pending = useContext(PendingInputContext);
  const key = useId();
  const typed = text.trim();
  useEffect(() => {
    pending?.set(key, typed);
    return () => pending?.set(key, "");
  }, [key, pending, typed]);
}
