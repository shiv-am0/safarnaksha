"use client";

import { useId, type ComponentProps } from "react";

import { cn } from "@/lib/utils";

import { FieldError } from "./choice-group";

const inputClasses =
  "w-full rounded-md border border-line-strong bg-surface-card px-3 py-2.5 type-body text-ink placeholder:text-ink-muted aria-invalid:border-danger";

interface FieldShellProps {
  label: string;
  hint?: string;
  error?: string;
  labelHidden?: boolean;
  /** Show "120 / 1000" under the field. */
  count?: { used: number; max: number };
  children: (ids: {
    inputId: string;
    describedBy: string | undefined;
  }) => React.ReactNode;
}

function FieldShell({
  label,
  hint,
  error,
  labelHidden,
  count,
  children,
}: FieldShellProps) {
  const inputId = useId();
  const hintId = `${inputId}-hint`;
  const errorId = `${inputId}-error`;
  const describedBy =
    [hint && hintId, error && errorId].filter(Boolean).join(" ") || undefined;
  return (
    <div className="flex flex-col gap-1">
      <label
        htmlFor={inputId}
        className={cn("type-label", labelHidden && "sr-only")}
      >
        {label}
      </label>
      {hint ? (
        <p id={hintId} className="type-body-sm text-ink-muted">
          {hint}
        </p>
      ) : null}
      {children({ inputId, describedBy })}
      {count ? (
        <p className="self-end type-caption text-ink-muted tabular-nums">
          {count.used} / {count.max}
        </p>
      ) : null}
      {error ? <FieldError id={errorId}>{error}</FieldError> : null}
    </div>
  );
}

type TextFieldProps = Omit<ComponentProps<"input">, "id"> & {
  label: string;
  hint?: string;
  error?: string;
  labelHidden?: boolean;
};

export function TextField({
  label,
  hint,
  error,
  labelHidden,
  className,
  ...props
}: TextFieldProps) {
  return (
    <FieldShell
      label={label}
      hint={hint}
      error={error}
      labelHidden={labelHidden}
    >
      {({ inputId, describedBy }) => (
        <input
          id={inputId}
          aria-describedby={describedBy}
          aria-invalid={error ? true : undefined}
          className={cn(inputClasses, "min-h-11", className)}
          {...props}
        />
      )}
    </FieldShell>
  );
}

type TextAreaProps = Omit<ComponentProps<"textarea">, "id"> & {
  label: string;
  hint?: string;
  error?: string;
  labelHidden?: boolean;
  maxLength: number;
  value: string;
};

export function TextArea({
  label,
  hint,
  error,
  labelHidden,
  className,
  ...props
}: TextAreaProps) {
  return (
    <FieldShell
      label={label}
      hint={hint}
      error={error}
      labelHidden={labelHidden}
      count={{ used: props.value.length, max: props.maxLength }}
    >
      {({ inputId, describedBy }) => (
        <textarea
          id={inputId}
          aria-describedby={describedBy}
          aria-invalid={error ? true : undefined}
          rows={4}
          className={cn(inputClasses, "resize-y", className)}
          {...props}
        />
      )}
    </FieldShell>
  );
}
