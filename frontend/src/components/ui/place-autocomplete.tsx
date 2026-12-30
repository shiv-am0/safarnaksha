"use client";

import { Combobox } from "@base-ui/react/combobox";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useId, useMemo, useRef, useState } from "react";

import { api, type Schemas } from "@/lib/api/client";
import { useDebouncedValue } from "@/lib/hooks/use-debounced-value";
import { cn } from "@/lib/utils";

import { FieldError } from "./choice-group";
import { Icon } from "./icon";

export type PlaceRef = Schemas["PlaceRef"];
type PlaceSuggestion = Schemas["PlaceSuggestion"];
type AutocompleteResult = Schemas["AutocompleteResult"];
type PlaceKind = "destination" | "city";

const MIN_QUERY = 2;
const DEBOUNCE_MS = 200;

async function fetchSuggestions(
  query: string,
  kind: PlaceKind,
  session: string,
): Promise<AutocompleteResult> {
  const { data, error } = await api.GET("/api/v1/places/autocomplete", {
    params: { query: { q: query, kind, session } },
  });
  if (error) throw new Error("Couldn't load places.");
  return data;
}

async function resolvePlace(
  suggestion: PlaceSuggestion,
  session: string,
): Promise<PlaceRef> {
  const { data, error } = await api.POST("/api/v1/places/resolve", {
    body: {
      place_id: suggestion.place_id,
      name: suggestion.main_text,
      session,
    },
  });
  if (error) throw new Error("Couldn't check that place.");
  return data;
}

/** A saved place shown as the selected suggestion, so the input displays its name. */
function asSuggestion(place: PlaceRef): PlaceSuggestion {
  return {
    place_id: place.place_id,
    main_text: place.name,
    secondary_text: [place.region, place.country_code]
      .filter(Boolean)
      .join(", "),
  };
}

interface PlaceAutocompleteProps {
  label: string;
  hint?: string;
  kind: PlaceKind;
  value: PlaceRef | null;
  onChange: (place: PlaceRef | null) => void;
  placeholder?: string;
  error?: string;
  labelHidden?: boolean;
}

/**
 * Type-ahead place search in two steps, as Google bills it (one "session" per search):
 * 1. while typing, the server suggests places (debounced, so not on every keystroke);
 * 2. picking one asks the server for its country, region and tags ("resolve"), which ends
 *    the session. A new session token is made for the next search.
 * The server does the matching (filter={null} tells Base UI not to filter again).
 */
export function PlaceAutocomplete({
  label,
  hint,
  kind,
  value,
  onChange,
  placeholder,
  error,
  labelHidden,
}: PlaceAutocompleteProps) {
  const id = useId();
  // One session token per search, made on first use (not during render: the page may be
  // pre-rendered on the server) and dropped once a place is picked.
  const sessionRef = useRef<string | null>(null);
  const session = () => (sessionRef.current ??= crypto.randomUUID());
  const [inputValue, setInputValue] = useState(value?.name ?? "");
  const query = useDebouncedValue(inputValue.trim(), DEBOUNCE_MS);

  const resolve = useMutation({
    mutationFn: (suggestion: PlaceSuggestion) =>
      resolvePlace(suggestion, session()),
    onSuccess: (place) => {
      sessionRef.current = null;
      onChange(place);
    },
  });
  const picking = resolve.isPending ? resolve.variables?.main_text : undefined;
  const enabled =
    query.length >= MIN_QUERY && query !== value?.name && query !== picking;

  const suggestions = useQuery({
    queryKey: ["places", kind, query],
    queryFn: () => fetchSuggestions(query, kind, session()),
    enabled,
  });
  const items = enabled ? (suggestions.data?.suggestions ?? []) : [];
  const attribution = enabled ? suggestions.data?.attribution : null;
  // While a pick is being checked, show the picked suggestion; otherwise the saved place.
  const pending = resolve.isPending ? (resolve.variables ?? null) : null;
  const saved = useMemo(() => (value ? asSuggestion(value) : null), [value]);
  const selected = pending ?? saved;

  let status = "";
  if (enabled && suggestions.isFetching) status = "Searching…";
  else if (enabled && suggestions.isError)
    status = "Couldn't load places. Check your connection.";
  else if (enabled && suggestions.isSuccess && items.length === 0)
    status = "No matching places yet.";

  const shownError =
    error ??
    (resolve.isError ? "Couldn't check that place. Pick it again." : undefined);
  const describedBy = [hint && `${id}-hint`, shownError && `${id}-error`]
    .filter(Boolean)
    .join(" ");

  return (
    <div className="flex flex-col gap-1">
      <label
        htmlFor={`${id}-input`}
        className={cn("type-label", labelHidden && "sr-only")}
      >
        {label}
      </label>
      {hint ? (
        <p id={`${id}-hint`} className="type-body-sm text-ink-muted">
          {hint}
        </p>
      ) : null}
      <Combobox.Root<PlaceSuggestion>
        items={items}
        filter={null}
        value={selected}
        onValueChange={(suggestion) => {
          if (suggestion) resolve.mutate(suggestion);
          else onChange(null);
        }}
        inputValue={inputValue}
        onInputValueChange={setInputValue}
        itemToStringLabel={(suggestion) => suggestion.main_text}
        isItemEqualToValue={(a, b) => a.place_id === b.place_id}
      >
        <div className="relative">
          <Icon
            icon="pin"
            size={18}
            className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-ink-muted"
          />
          <Combobox.Input
            id={`${id}-input`}
            placeholder={placeholder}
            aria-describedby={describedBy || undefined}
            aria-invalid={shownError ? true : undefined}
            className="min-h-11 w-full rounded-md border border-line-strong bg-surface-card py-2.5 pr-3 pl-10 type-body text-ink placeholder:text-ink-muted aria-invalid:border-danger"
          />
        </div>
        <Combobox.Portal>
          <Combobox.Positioner
            sideOffset={4}
            className="z-50 w-(--anchor-width)"
          >
            <Combobox.Popup className="max-h-80 overflow-y-auto rounded-md border border-line-strong bg-surface-raised p-1 text-ink shadow-3">
              <Combobox.Status className="px-3 py-2 type-body-sm text-ink-muted empty:hidden">
                {status}
              </Combobox.Status>
              <Combobox.List>
                {(suggestion: PlaceSuggestion) => (
                  <Combobox.Item
                    key={suggestion.place_id}
                    value={suggestion}
                    className="flex min-h-11 cursor-pointer flex-col justify-center rounded-sm px-3 py-1.5 data-highlighted:bg-brand-soft data-highlighted:text-on-brand-soft"
                  >
                    <span className="type-label">{suggestion.main_text}</span>
                    {suggestion.secondary_text ? (
                      <span className="type-caption text-ink-muted">
                        {suggestion.secondary_text}
                      </span>
                    ) : null}
                  </Combobox.Item>
                )}
              </Combobox.List>
              {attribution && items.length > 0 ? (
                // Google requires its attribution inside the suggestions box (D-027).
                <p
                  translate="no"
                  className="google-attribution px-3 pt-2 pb-1 text-right"
                >
                  {attribution}
                </p>
              ) : null}
            </Combobox.Popup>
          </Combobox.Positioner>
        </Combobox.Portal>
      </Combobox.Root>
      <p
        aria-live="polite"
        className="type-caption text-ink-muted empty:hidden"
      >
        {resolve.isPending ? "Checking place…" : ""}
      </p>
      {shownError ? (
        <FieldError id={`${id}-error`}>{shownError}</FieldError>
      ) : null}
    </div>
  );
}
