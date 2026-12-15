import type { LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

/** The design system's original 24px icons (docs/design/system), 1.8px rounded stroke. */
const PATHS = {
  check: "M5 12.5l4.5 4.5L19 7.5",
  plus: "M12 5v14M5 12h14",
  minus: "M5 12h14",
  close: "M6 6l12 12M18 6L6 18",
  lock: "M7 11V8a5 5 0 0 1 10 0v3M5 11h14v10H5z",
  unlock: "M7 11V8a5 5 0 0 1 9.6-2M5 11h14v10H5z",
  verified:
    "M12 3l7.5 3v5.5c0 4.6-3.2 8-7.5 9.5-4.3-1.5-7.5-4.9-7.5-9.5V6zM8.5 12l2.5 2.5 4.5-5",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v6M12 7.5v.5",
  alert: "M12 4l9.5 16.5h-19zM12 10v4.5M12 17.5v.5",
  mountain: "M3 19l6-11 4 7 2.5-3.5L21 19z",
  wave: "M3 9c3-3 6 3 9 0s6-3 9 0M3 15c3-3 6 3 9 0s6-3 9 0",
  food: "M3 11h18a9 9 0 0 1-18 0zM9 4v3M13 3v4M17 4v3",
  heritage: "M4 21h16M6 21V11M10 21V11M14 21V11M18 21V11M3 10l9-7 9 7z",
  leaf: "M5 19C5 9 11 4 20 4c0 10-6 15-15 15zM5 19l8-8",
  user: "M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c0-4.4 3.6-7 8-7s8 2.6 8 7",
  pin: "M12 21s7-6.2 7-11.5a7 7 0 1 0-14 0C5 14.8 12 21 12 21zM12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
} as const;

export type DesignIconName = keyof typeof PATHS;
/** A design icon by name, or a lucide icon for gaps in the design set (drawn at the same stroke). */
export type IconSpec = DesignIconName | LucideIcon;

export const ICON_STROKE = 1.8;

interface IconProps {
  icon: IconSpec;
  size?: number;
  /** Give a label only if the icon carries meaning on its own; otherwise it's hidden. */
  label?: string;
  className?: string;
}

export function Icon({ icon, size = 20, label, className }: IconProps) {
  const a11y = label
    ? { role: "img" as const, "aria-label": label }
    : { "aria-hidden": true as const };
  if (typeof icon !== "string") {
    const Lucide = icon;
    return (
      <Lucide
        size={size}
        strokeWidth={ICON_STROKE}
        className={cn("shrink-0", className)}
        focusable="false"
        {...a11y}
      />
    );
  }
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={ICON_STROKE}
      strokeLinecap="round"
      strokeLinejoin="round"
      focusable="false"
      className={cn("shrink-0", className)}
      {...a11y}
    >
      <path d={PATHS[icon]} />
    </svg>
  );
}
