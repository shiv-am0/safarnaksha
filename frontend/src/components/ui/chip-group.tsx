"use client";

import { useId, useState } from "react";

import { cn } from "@/lib/utils";

import type { ChoiceOption } from "./choice-group";
import { FieldError } from "./choice-group";
import { Icon } from "./icon";

interface ChipGroupProps<V extends string> {
  legend: string;
  hint?: string;
  options: readonly ChoiceOption<V>[];
  value: readonly V[];
  onChange: (value: V[]) => void;
  /** Most chips that can be on at once. At the limit, extra taps explain instead of failing silently. */
  max?: number;
  legendHidden?: boolean;
  error?: string;
}

/**
 * Multi-select chips for longer option lists (more than the 6 a ChoiceGroup should hold).
 * Each chip is a toggle button (aria-pressed); the check mark shows state without colour.
 */
export function ChipGroup<V extends string>({
  legend,
  hint,
  options,
  value,
  onChange,
  max,
  legendHidden,
  error,
}: ChipGroupProps<V>) {
  const id = useId();
  const [limitMessage, setLimitMessage] = useState("");
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`]
    .filter(Boolean)
    .join(" ");

  const toggle = (option: V) => {
    if (value.includes(option)) {
      setLimitMessage("");
      onChange(value.filter((v) => v !== option));
      return;
    }
    if (max === 1) {
      // Single choice: a tap replaces the selection.
      setLimitMessage("");
      onChange([option]);
      return;
    }
    if (max !== undefined && value.length >= max) {
      setLimitMessage(
        `You can pick up to ${max}. Remove one to choose another.`,
      );
      return;
    }
    setLimitMessage("");
    onChange([...value, option]);
  };

  return (
    <fieldset className="min-w-0" aria-describedby={describedBy || undefined}>
      <legend className={cn("mb-1 type-label", legendHidden && "sr-only")}>
        {legend}
      </legend>
      {hint ? (
        <p id={`${id}-hint`} className="type-body-sm text-ink-muted">
          {hint}
        </p>
      ) : null}
      <ul className="mt-3 flex flex-wrap gap-2">
        {options.map((option) => {
          const on = value.includes(option.value);
          return (
            <li key={option.value}>
              <button
                type="button"
                aria-pressed={on}
                onClick={() => toggle(option.value)}
                className={cn(
                  "inline-flex min-h-11 items-center gap-1.5 rounded-pill border border-line-strong bg-surface-card px-4 type-body-sm text-ink transition-colors duration-(--duration-fast) ease-standard hover:bg-surface-sunken",
                  on &&
                    "border-brand bg-brand-soft text-on-brand-soft hover:bg-brand-soft",
                )}
              >
                {on ? <Icon icon="check" size={14} /> : null}
                {option.icon ? <Icon icon={option.icon} size={16} /> : null}
                {option.label}
              </button>
            </li>
          );
        })}
      </ul>
      <p
        aria-live="polite"
        className="mt-2 type-body-sm text-warning empty:hidden"
      >
        {limitMessage}
      </p>
      {error ? <FieldError id={`${id}-error`}>{error}</FieldError> : null}
    </fieldset>
  );
}
