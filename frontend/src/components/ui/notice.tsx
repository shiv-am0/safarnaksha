import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { Icon, type DesignIconName } from "./icon";

type Tone = "info" | "success" | "warning" | "danger";

const ICONS: Record<Tone, DesignIconName> = {
  info: "info",
  success: "check",
  warning: "alert",
  danger: "alert",
};

const ICON_TINT: Record<Tone, string> = {
  info: "bg-brand-soft text-on-brand-soft",
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  danger: "bg-danger-soft text-danger",
};

interface NoticeProps {
  tone?: Tone;
  title: string;
  children?: ReactNode;
  action?: ReactNode;
  className?: string;
}

/**
 * The design system's Toast look, shown in place (not floating): confirms what happened or
 * reports a problem. Errors say what happened and what is safe ("Your answers are kept").
 * Danger uses role="alert" (announced at once); others use role="status" (polite).
 */
export function Notice({
  tone = "info",
  title,
  children,
  action,
  className,
}: NoticeProps) {
  return (
    <div
      role={tone === "danger" ? "alert" : "status"}
      className={cn(
        "flex flex-wrap items-center gap-3 rounded-md border border-line-strong bg-surface-raised py-3 pr-3 pl-4 shadow-3",
        className,
      )}
    >
      <span
        className={cn(
          "grid size-7 shrink-0 place-items-center rounded-full",
          ICON_TINT[tone],
        )}
      >
        <Icon icon={ICONS[tone]} size={18} />
      </span>
      <div className="min-w-36 flex-1">
        <p className="type-label">{title}</p>
        {children ? (
          <div className="type-body-sm text-ink-muted">{children}</div>
        ) : null}
      </div>
      {action}
    </div>
  );
}
