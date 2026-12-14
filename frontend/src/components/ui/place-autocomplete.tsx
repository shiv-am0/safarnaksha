"use client";

import { Combobox } from "@base-ui/react/combobox";
import { useQuery } from "@tanstack/react-query";
import { useId, useState } from "react";

import { api, type Schemas } from "@/lib/api/client";
import { useDebouncedValue } from "@/lib/hooks/use-debounced-value";
import { cn } from "@/lib/utils";

import { FieldError } from "./choice-group";
import { Icon } from "./icon";

export type PlaceRef = Schemas["PlaceRef"];
type PlaceKind = "destination" | "city";

const MIN_QUERY = 2;
const DEBOUNCE_MS = 200;

async function fetchPlaces(
  query: string,
  kind: PlaceKind,
): Promise<PlaceRef[]> {
  const { data, error } = await api.GET("/api/v1/places/autocomplete", {
    params: { query: { q: query, kind } },
  });
  if (error) throw new Error("Couldn't load places.");
  return data;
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
 * Type-ahead place search. The server does the matching (filter={null} tells Base UI not to
 * filter again), the query is debounced so we don't call the API on every keystroke, and
 * the chosen value is the whole place object (ID, country, tags), not just its name.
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
  const [inputValue, setInputValue] = useState(value?.name ?? "");
  const query = useDebouncedValue(inputValue.trim(), DEBOUNCE_MS);
  const enabled = query.length >= MIN_QUERY && query !== value?.name;

  const places = useQuery({
    queryKey: ["places", kind, query],
    queryFn: () => fetchPlaces(query, kind),
    enabled,
  });
  const items = enabled ? (places.data ?? []) : [];

  let status = "";
  if (enabled && places.isFetching) status = "Searching…";
  else if (enabled && places.isError)
    status = "Couldn't load places. Check your connection.";
  else if (enabled && places.isSuccess && items.length === 0)
    status = "No matching places yet.";

  const describedBy = [hint && `${id}-hint`, error && `${id}-error`]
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
      <Combobox.Root<PlaceRef>
        items={items}
        filter={null}
        value={value}
        onValueChange={(place) => onChange(place)}
        inputValue={inputValue}
        onInputValueChange={setInputValue}
        itemToStringLabel={(place) => place.name}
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
            aria-invalid={error ? true : undefined}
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
                {(place: PlaceRef) => (
                  <Combobox.Item
                    key={place.place_id}
                    value={place}
                    className="flex min-h-11 cursor-pointer flex-col justify-center rounded-sm px-3 py-1.5 data-highlighted:bg-brand-soft data-highlighted:text-on-brand-soft"
                  >
                    <span className="type-label">{place.name}</span>
                    <span className="type-caption text-ink-muted">
                      {[place.region, place.country_code]
                        .filter(Boolean)
                        .join(", ")}
                    </span>
                  </Combobox.Item>
                )}
              </Combobox.List>
            </Combobox.Popup>
          </Combobox.Positioner>
        </Combobox.Portal>
      </Combobox.Root>
      {error ? <FieldError id={`${id}-error`}>{error}</FieldError> : null}
    </div>
  );
}
