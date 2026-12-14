"use client";

import { useId } from "react";

import { cn } from "@/lib/utils";

import { Icon, type IconSpec } from "./icon";

export interface ChoiceOption<V extends string> {
  value: V;
  label: string;
  description?: string;
  icon?: IconSpec;
}

interface BaseProps<V extends string> {
  legend: string;
  hint?: string;
  options: readonly ChoiceOption<V>[];
  /** Visually hide the legend when the screen already shows the question as a heading. */
  legendHidden?: boolean;
  error?: string;
}

type ChoiceGroupProps<V extends string> = BaseProps<V> &
  (
    | { multiple?: false; value: V | null; onChange: (value: V) => void }
    | { multiple: true; value: readonly V[]; onChange: (value: V[]) => void }
  );

/**
 * Choice cards for one question with 2–6 answers (design system). Native radios (single)
 * or checkboxes (multiple): keyboard support comes from the browser (Tab into the group,
 * arrows between radios, Space toggles checkboxes). The tick's shape (round vs square)
 * tells which kind it is; selection never relies on colour alone.
 */
export function ChoiceGroup<V extends string>(props: ChoiceGroupProps<V>) {
  const name = useId();
  const hintId = `${name}-hint`;
  const errorId = `${name}-error`;
  const describedBy = [props.hint && hintId, props.error && errorId]
    .filter(Boolean)
    .join(" ");

  const isOn = (value: V) =>
    props.multiple ? props.value.includes(value) : props.value === value;

  const toggle = (value: V) => {
    if (props.multiple) {
      const next = isOn(value)
        ? props.value.filter((v) => v !== value)
        : [...props.value, value];
      props.onChange(next);
    } else {
      props.onChange(value);
    }
  };

  return (
    <fieldset className="min-w-0" aria-describedby={describedBy || undefined}>
      <legend
        className={cn("mb-1 type-label", props.legendHidden && "sr-only")}
      >
        {props.legend}
      </legend>
      {props.hint ? (
        <p id={hintId} className="type-body-sm text-ink-muted">
          {props.hint}
        </p>
      ) : null}
      <div className="mt-3 grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] gap-3">
        {props.options.map((option) => {
          const on = isOn(option.value);
          return (
            <label
              key={option.value}
              data-state={on ? "on" : "off"}
              className={cn(
                "relative flex cursor-pointer flex-col gap-1 rounded-lg border border-line-strong bg-surface-card p-4 pr-10 transition-colors duration-(--duration-fast) ease-standard has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-focus",
                on &&
                  "border-brand bg-brand-soft shadow-[inset_0_0_0_1px_var(--brand)]",
              )}
            >
              <input
                type={props.multiple ? "checkbox" : "radio"}
                name={name}
                value={option.value}
                checked={on}
                onChange={() => toggle(option.value)}
                className="absolute inset-0 m-0 cursor-pointer opacity-0"
              />
              <span
                aria-hidden="true"
                className={cn(
                  "absolute top-3 right-3 grid size-5 place-items-center border-[1.5px] border-line-strong",
                  props.multiple ? "rounded-sm" : "rounded-pill",
                  on && "border-brand bg-brand text-on-brand",
                )}
              >
                {on ? <Icon icon="check" size={14} /> : null}
              </span>
              {option.icon ? (
                <Icon
                  icon={option.icon}
                  size={28}
                  className="mb-2 text-brand"
                />
              ) : null}
              <span className="type-label">{option.label}</span>
              {option.description ? (
                <span
                  className={cn(
                    "type-body-sm",
                    on ? "text-ink" : "text-ink-muted",
                  )}
                >
                  {option.description}
                </span>
              ) : null}
            </label>
          );
        })}
      </div>
      {props.error ? <FieldError id={errorId}>{props.error}</FieldError> : null}
    </fieldset>
  );
}

export function FieldError({ id, children }: { id: string; children: string }) {
  return (
    <p
      id={id}
      className="mt-2 flex items-center gap-2 type-body-sm text-danger"
    >
      <Icon icon="alert" size={16} />
      {children}
    </p>
  );
}
