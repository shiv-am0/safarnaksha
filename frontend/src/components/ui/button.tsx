"use client";

import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

import { Icon, type IconSpec } from "./icon";

/**
 * Button (design system). Labels are verbs that say what happens.
 * - primary: one per view · secondary: alternatives · tertiary: low emphasis, inline
 * - delight: marigold, at most one per screen, for optional playful actions ("Surprise me")
 * Don't disable a submit button to signal missing answers: let it be pressed and say what's
 * missing. `loading` keeps it focusable and ignores repeat clicks (no double submits).
 */
const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 rounded-md border border-transparent type-label whitespace-nowrap select-none transition-[background-color,transform] duration-(--duration-fast) ease-standard active:translate-y-px disabled:cursor-not-allowed disabled:border-line disabled:bg-surface-sunken disabled:text-ink-muted disabled:translate-y-0 aria-busy:cursor-progress",
  {
    variants: {
      variant: {
        primary: "bg-brand text-on-brand hover:bg-brand-hover",
        secondary:
          "border-line-strong bg-surface-card text-ink hover:bg-surface-sunken",
        tertiary:
          "bg-transparent px-3 text-brand hover:bg-brand-soft hover:text-on-brand-soft",
        delight: "bg-accent text-on-accent hover:brightness-105",
      },
      size: {
        md: "min-h-11 px-5 py-2",
        sm: "min-h-8 px-3 py-1",
      },
    },
    compoundVariants: [{ variant: "tertiary", size: "md", className: "px-3" }],
    defaultVariants: { variant: "primary", size: "md" },
  },
);

type ButtonProps = ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & {
    loading?: boolean;
    icon?: IconSpec;
  };

function Button({
  className,
  variant,
  size,
  loading = false,
  icon,
  type = "button",
  onClick,
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      data-slot="button"
      aria-busy={loading || undefined}
      className={cn(buttonVariants({ variant, size }), className)}
      onClick={(event) => {
        if (loading) {
          event.preventDefault();
          return;
        }
        onClick?.(event);
      }}
      {...props}
    >
      {loading ? (
        <span
          aria-hidden="true"
          className="size-4 animate-spin rounded-full border-2 border-current border-r-transparent"
        />
      ) : icon ? (
        <Icon icon={icon} size={18} />
      ) : null}
      {children}
    </button>
  );
}

export { Button, buttonVariants };
