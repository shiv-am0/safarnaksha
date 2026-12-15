"use client";

import { useId } from "react";

import { cn } from "@/lib/utils";

import { Icon } from "./icon";

interface CounterProps {
  label: string;
  /** Screen readers hear "Add adult" / "Remove adult". */
  itemName: string;
  hint?: string;
  min?: number;
  max?: number;
  value: number;
  onChange: (value: number) => void;
}

/**
 * Small whole numbers (travellers, nights). At a limit the button looks dashed and does
 * nothing, but stays focusable, so keyboard focus is never lost (design rule).
 */
export function Counter({
  label,
  itemName,
  hint,
  min = 0,
  max = 20,
  value,
  onChange,
}: CounterProps) {
  const id = useId();
  const step = (delta: number) => {
    const next = Math.min(max, Math.max(min, value + delta));
    if (next !== value) onChange(next);
  };

  const roundButton = (delta: number, verb: string, atLimit: boolean) => (
    <button
      type="button"
      aria-label={`${verb} ${itemName}`}
      aria-disabled={atLimit || undefined}
      onClick={() => step(delta)}
      className={cn(
        "grid size-11 shrink-0 place-items-center rounded-pill border border-line-strong bg-surface-card hover:bg-surface-sunken",
        atLimit &&
          "cursor-not-allowed border-dashed bg-surface-sunken text-ink-muted",
      )}
    >
      <Icon icon={delta > 0 ? "plus" : "minus"} size={18} />
    </button>
  );

  return (
    <div
      role="group"
      aria-labelledby={`${id}-label`}
      className="flex items-center justify-between gap-4 py-3"
    >
      <div>
        <div id={`${id}-label`} className="type-label">
          {label}
        </div>
        {hint ? (
          <div className="type-body-sm text-ink-muted">{hint}</div>
        ) : null}
      </div>
      <div className="flex items-center gap-3">
        {roundButton(-1, "Remove", value <= min)}
        <output
          aria-live="polite"
          className="min-w-7 text-center text-lg font-bold tabular-nums"
        >
          {value}
        </output>
        {roundButton(1, "Add", value >= max)}
      </div>
    </div>
  );
}
