import { useId } from "react";

interface ProgressBarProps {
  label: string;
  value: number;
  max?: number;
  /** What screen readers and the visible counter say, e.g. "Question 3 of 11". */
  valueText?: string;
}

/** How far through a known number of steps someone is (design system). */
export function ProgressBar({
  label,
  value,
  max = 100,
  valueText,
}: ProgressBarProps) {
  const id = useId();
  const clamped = Math.min(max, Math.max(0, value));
  const text = valueText ?? `${Math.round((clamped / max) * 100)}%`;
  return (
    <div>
      <div className="flex items-center justify-between gap-3">
        <span id={id} className="type-label">
          {label}
        </span>
        <span className="type-body-sm text-ink-muted">{text}</span>
      </div>
      <div
        role="progressbar"
        aria-labelledby={id}
        aria-valuemin={0}
        aria-valuemax={max}
        aria-valuenow={clamped}
        aria-valuetext={text}
        className="mt-2 h-2.5 overflow-hidden rounded-pill border border-line-strong bg-surface-sunken"
      >
        <div
          className="h-full rounded-pill bg-brand transition-[width] duration-(--duration-base) ease-standard"
          style={{ width: `${(clamped / max) * 100}%` }}
        />
      </div>
    </div>
  );
}
