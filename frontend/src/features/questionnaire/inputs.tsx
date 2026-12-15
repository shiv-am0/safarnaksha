"use client";

import { useId, useState } from "react";

import { Button } from "@/components/ui/button";
import { ChipGroup } from "@/components/ui/chip-group";
import { ChoiceGroup, FieldError } from "@/components/ui/choice-group";
import { Counter } from "@/components/ui/counter";
import { Icon } from "@/components/ui/icon";
import { PlaceAutocomplete } from "@/components/ui/place-autocomplete";
import { TextArea, TextField } from "@/components/ui/text-field";

import { daysBetween, formatMoney, plural } from "./format";
import * as O from "./options";
import { countryName } from "./summary";
import type { Answers, PlaceRef, QuestionId } from "./types";

/** Sets one answer; null clears it. */
export type SetAnswer = <Q extends QuestionId>(
  id: Q,
  value: Answers[Q] | null,
) => void;

interface InputProps {
  answers: Answers;
  set: SetAnswer;
  /** The screen heading already asks the question, so field legends are visually hidden. */
  legend: string;
  error?: string;
}

const selectClasses =
  "min-h-11 rounded-md border border-line-strong bg-surface-card px-3 type-body text-ink";

// --- Basics ---------------------------------------------------------------------------------

function DestinationInput({ answers, set, legend, error }: InputProps) {
  const destination = answers.destination;
  const kind = destination?.kind ?? "place";
  const shortlist = destination?.kind === "shortlist" ? destination.places : [];
  const [adding, setAdding] = useState<PlaceRef | null>(null);
  const [mode, setMode] = useState<"place" | "shortlist" | "suggest">(kind);

  const chooseKind = (next: "place" | "shortlist" | "suggest") => {
    if (next === "suggest") set("destination", { kind: "suggest" });
    else if (next === "place") set("destination", null);
    else set("destination", shortlist.length ? destination! : null);
    setMode(next);
  };

  const addToShortlist = (place: PlaceRef | null) => {
    setAdding(null);
    if (!place || shortlist.some((p) => p.place_id === place.place_id)) return;
    const places = [...shortlist, place].slice(0, 3);
    // A shortlist of one isn't valid yet; keep it until a second place is added.
    set("destination", { kind: "shortlist", places });
  };

  return (
    <div className="flex flex-col gap-5">
      <ChoiceGroup
        legend="How do you want to choose?"
        options={[
          { value: "place", label: "I know where", icon: "pin" },
          {
            value: "shortlist",
            label: "Choosing between a few",
            description: "2 or 3 places",
          },
          {
            value: "suggest",
            label: "Suggest for me",
            icon: "leaf",
            description: "We'll suggest 3",
          },
        ]}
        value={mode}
        onChange={chooseKind}
      />
      {mode === "place" ? (
        <PlaceAutocomplete
          label={legend}
          labelHidden
          kind="destination"
          value={destination?.kind === "place" ? destination.place : null}
          onChange={(place) =>
            set("destination", place ? { kind: "place", place } : null)
          }
          placeholder="Search a city, region or country"
          error={error}
        />
      ) : null}
      {mode === "shortlist" ? (
        <div className="flex flex-col gap-3">
          <ul className="flex flex-wrap gap-2" aria-label="Shortlisted places">
            {shortlist.map((place) => (
              <li
                key={place.place_id}
                className="inline-flex min-h-9 items-center gap-1 rounded-pill bg-brand-soft py-1 pr-1 pl-3 type-body-sm text-on-brand-soft"
              >
                {place.name}
                <button
                  type="button"
                  aria-label={`Remove ${place.name}`}
                  className="grid size-7 place-items-center rounded-full hover:bg-surface-card"
                  onClick={() => {
                    const places = shortlist.filter(
                      (p) => p.place_id !== place.place_id,
                    );
                    set(
                      "destination",
                      places.length ? { kind: "shortlist", places } : null,
                    );
                  }}
                >
                  <Icon icon="close" size={14} />
                </button>
              </li>
            ))}
          </ul>
          {shortlist.length < 3 ? (
            <PlaceAutocomplete
              key={shortlist.length}
              label={shortlist.length ? "Add another place" : "Add a place"}
              kind="destination"
              value={adding}
              onChange={addToShortlist}
              placeholder="Search a city, region or country"
              error={error}
            />
          ) : (
            <p className="type-body-sm text-ink-muted">
              That&apos;s 3. Remove one to swap it.
            </p>
          )}
        </div>
      ) : null}
      {mode === "suggest" ? (
        <p className="type-body text-ink-muted">
          After your answers, we&apos;ll suggest 3 places that fit. (Suggestions
          arrive with trip planning, in the next phase.)
        </p>
      ) : null}
    </div>
  );
}

function DatesInput({ answers, set, error }: InputProps) {
  const dates = answers.dates;
  const [kind, setKind] = useState<"exact" | "flexible">(
    dates?.kind ?? "exact",
  );
  const exact =
    dates?.kind === "exact"
      ? dates
      : { kind: "exact" as const, start: "", end: "" };
  const flexible =
    dates?.kind === "flexible"
      ? dates
      : { kind: "flexible" as const, month: "", num_days: 5 };
  const id = useId();

  const setExact = (start: string, end: string) =>
    set("dates", start || end ? { kind: "exact", start, end } : null);

  return (
    <div className="flex flex-col gap-5">
      <ChoiceGroup
        legend="Do you know the dates?"
        options={[
          { value: "exact", label: "Exact dates" },
          { value: "flexible", label: "Just the month" },
        ]}
        value={kind}
        onChange={(next) => {
          setKind(next);
          set("dates", null);
        }}
      />
      {kind === "exact" ? (
        <div className="grid grid-cols-2 gap-3">
          <TextField
            label="Start"
            type="date"
            value={exact.start}
            onChange={(e) =>
              setExact(e.target.value, exact.end || e.target.value)
            }
          />
          <TextField
            label="End"
            type="date"
            value={exact.end}
            min={exact.start || undefined}
            onChange={(e) => setExact(exact.start, e.target.value)}
          />
          {exact.start && exact.end && exact.end >= exact.start ? (
            <p className="col-span-2 type-body-sm text-ink-muted">
              {plural(daysBetween(exact.start, exact.end), "day")}
            </p>
          ) : null}
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          <TextField
            label="Month"
            type="month"
            value={flexible.month}
            onChange={(e) =>
              set(
                "dates",
                e.target.value ? { ...flexible, month: e.target.value } : null,
              )
            }
          />
          <Counter
            label="How many days?"
            itemName="day"
            min={1}
            max={30}
            value={flexible.num_days}
            onChange={(num_days) =>
              set("dates", flexible.month ? { ...flexible, num_days } : null)
            }
          />
        </div>
      )}
      {error ? <FieldError id={`${id}-error`}>{error}</FieldError> : null}
    </div>
  );
}

function TravellersInput({ answers, set, error }: InputProps) {
  const t = {
    adults: answers.travellers?.adults ?? 1,
    children: answers.travellers?.children ?? 0,
    child_ages: answers.travellers?.child_ages ?? [],
    seniors: answers.travellers?.seniors ?? 0,
  };
  const id = useId();
  const update = (patch: Partial<typeof t>) =>
    set("travellers", { ...t, ...patch });

  return (
    <div className="flex flex-col">
      <Counter
        label="Adults"
        itemName="adult"
        hint="18 to 59"
        min={0}
        max={20}
        value={t.adults}
        onChange={(adults) => update({ adults })}
      />
      <Counter
        label="Children"
        itemName="child"
        hint="Under 18"
        min={0}
        max={10}
        value={t.children}
        onChange={(children) =>
          update({
            children,
            child_ages: [...t.child_ages, 8].slice(0, children),
          })
        }
      />
      {t.children > 0 ? (
        <fieldset className="mb-2 rounded-lg bg-surface-sunken p-3">
          <legend className="sr-only">Children&apos;s ages</legend>
          <p className="mb-2 type-body-sm text-ink-muted">
            Ages help us pick kid-friendly places and pace.
          </p>
          <div className="flex flex-wrap gap-3">
            {t.child_ages.map((age, index) => (
              <label key={index} className="flex flex-col gap-1 type-label">
                Child {index + 1}
                <select
                  className={selectClasses}
                  value={age}
                  onChange={(e) => {
                    const ages = [...t.child_ages];
                    ages[index] = Number(e.target.value);
                    update({ child_ages: ages });
                  }}
                >
                  {Array.from({ length: 18 }, (_, n) => (
                    <option key={n} value={n}>
                      {n === 0 ? "Under 1" : plural(n, "year")}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
        </fieldset>
      ) : null}
      <Counter
        label="Seniors"
        itemName="senior"
        hint="60 and over"
        min={0}
        max={20}
        value={t.seniors}
        onChange={(seniors) => update({ seniors })}
      />
      {error ? <FieldError id={`${id}-error`}>{error}</FieldError> : null}
    </div>
  );
}

function BudgetInput({ answers, set, error }: InputProps) {
  const budget = answers.budget;
  const currency = budget?.currency ?? "INR";
  const [text, setText] = useState(budget ? String(budget.amount) : "");
  const travellers =
    (answers.travellers?.adults ?? 0) +
    (answers.travellers?.children ?? 0) +
    (answers.travellers?.seniors ?? 0);
  const d = answers.dates;
  const days =
    d?.kind === "exact" && d.start && d.end
      ? daysBetween(d.start, d.end)
      : d?.kind === "flexible"
        ? d.num_days
        : 0;
  const amount = budget?.amount ?? 0;

  return (
    <div className="flex flex-col gap-3">
      <div className="grid grid-cols-[1fr_auto] items-end gap-3">
        <TextField
          label="Total budget"
          inputMode="numeric"
          autoComplete="off"
          placeholder="90000"
          value={text}
          error={error}
          onChange={(e) => {
            const digits = e.target.value.replace(/[^\d]/g, "");
            setText(digits);
            set("budget", digits ? { amount: Number(digits), currency } : null);
          }}
        />
        <label className="flex flex-col gap-1 type-label">
          Currency
          <select
            className={selectClasses}
            value={currency}
            onChange={(e) =>
              set("budget", {
                amount,
                currency: e.target.value as NonNullable<
                  Answers["budget"]
                >["currency"],
              })
            }
          >
            {O.CURRENCY.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      {amount > 0 ? (
        <p className="type-body text-ink" aria-live="polite">
          {formatMoney(amount, currency)} in total
          {travellers > 0 && days > 0 ? (
            <span className="text-ink-muted">
              {" "}
              · about{" "}
              {formatMoney(
                Math.round(amount / travellers / days),
                currency,
              )}{" "}
              per person per day (Estimate)
            </span>
          ) : null}
        </p>
      ) : null}
    </div>
  );
}

// --- Small building blocks -------------------------------------------------------------------

function RankInput({ answers, set }: InputProps) {
  const order =
    answers.spend_priority ?? O.SPEND_AREA.map((option) => option.value);
  const move = (from: number, to: number) => {
    const next = [...order];
    const [item] = next.splice(from, 1);
    next.splice(to, 0, item!);
    set("spend_priority", next);
  };
  return (
    <ol
      className="flex flex-col gap-2"
      aria-label="Spending priority, most important first"
    >
      {order.map((value, index) => {
        const label = O.labelOf(O.SPEND_AREA, value);
        return (
          <li
            key={value}
            className="flex items-center gap-3 rounded-lg border border-line-strong bg-surface-card p-2 pl-4"
          >
            <span className="w-5 type-label text-ink-muted tabular-nums">
              {index + 1}
            </span>
            <span className="flex-1 type-label">{label}</span>
            <Button
              variant="tertiary"
              size="sm"
              aria-label={`Move ${label} up`}
              disabled={index === 0}
              onClick={() => move(index, index - 1)}
            >
              Up
            </Button>
            <Button
              variant="tertiary"
              size="sm"
              aria-label={`Move ${label} down`}
              disabled={index === order.length - 1}
              onClick={() => move(index, index + 1)}
            >
              Down
            </Button>
          </li>
        );
      })}
    </ol>
  );
}

function TagListInput({
  label,
  values,
  onChange,
}: {
  label: string;
  values: string[];
  onChange: (values: string[]) => void;
}) {
  const [text, setText] = useState("");
  const add = () => {
    const tag = text.trim().slice(0, 40);
    if (tag && !values.includes(tag) && values.length < 20)
      onChange([...values, tag]);
    setText("");
  };
  return (
    <div className="flex flex-col gap-2">
      <TextField
        label={label}
        value={text}
        maxLength={40}
        hint="Press Enter to add."
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            add();
          }
        }}
      />
      {values.length ? (
        <ul className="flex flex-wrap gap-2" aria-label={label}>
          {values.map((tag) => (
            <li
              key={tag}
              className="inline-flex min-h-9 items-center gap-1 rounded-pill bg-surface-sunken py-1 pr-1 pl-3 type-body-sm"
            >
              {tag}
              <button
                type="button"
                aria-label={`Remove ${tag}`}
                className="grid size-7 place-items-center rounded-full hover:bg-surface-card"
                onClick={() => onChange(values.filter((v) => v !== tag))}
              >
                <Icon icon="close" size={14} />
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

/** Common passports first; the list is short on purpose (MVP). */
const PASSPORTS = [
  "IN",
  "US",
  "GB",
  "CA",
  "AU",
  "AE",
  "SG",
  "NP",
  "BD",
  "LK",
  "DE",
  "FR",
  "NZ",
  "MY",
];

function OccasionsInput({ answers, set }: InputProps) {
  const occasions = answers.special_occasions ?? [];
  const update = (next: typeof occasions) =>
    set("special_occasions", next.length ? next : null);
  return (
    <div className="flex flex-col gap-3">
      {occasions.map((occasion, index) => (
        <div
          key={index}
          className="grid grid-cols-[1fr_1fr_auto] items-end gap-2"
        >
          <label className="flex flex-col gap-1 type-label">
            Occasion
            <select
              className={selectClasses}
              value={occasion.kind}
              onChange={(e) => {
                const next = [...occasions];
                next[index] = {
                  ...occasion,
                  kind: e.target.value as typeof occasion.kind,
                };
                update(next);
              }}
            >
              {O.OCCASION_KIND.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          <TextField
            label="Date"
            type="date"
            value={occasion.date}
            onChange={(e) => {
              const next = [...occasions];
              next[index] = { ...occasion, date: e.target.value };
              update(next);
            }}
          />
          <Button
            variant="tertiary"
            aria-label={`Remove occasion ${index + 1}`}
            onClick={() => update(occasions.filter((_, i) => i !== index))}
          >
            <Icon icon="close" size={18} />
          </Button>
        </div>
      ))}
      {occasions.length < 5 ? (
        <Button
          variant="secondary"
          icon="plus"
          className="self-start"
          onClick={() =>
            update([
              ...occasions,
              { kind: "birthday", date: new Date().toISOString().slice(0, 10) },
            ])
          }
        >
          Add an occasion
        </Button>
      ) : null}
    </div>
  );
}

const yesNo = (value: boolean | null | undefined) =>
  value == null ? null : value ? ("yes" as const) : ("no" as const);

// --- One input per question --------------------------------------------------------------

export function QuestionInput({
  id,
  ...props
}: InputProps & { id: QuestionId }) {
  const { answers, set, legend, error } = props;
  const common = { legend, legendHidden: true, error } as const;

  switch (id) {
    case "destination":
      return <DestinationInput {...props} />;
    case "starting_city":
      return (
        <PlaceAutocomplete
          label={legend}
          labelHidden
          kind="city"
          value={answers.starting_city ?? null}
          onChange={(place) => set("starting_city", place)}
          placeholder="Search your city"
          error={error}
        />
      );
    case "dates":
      return <DatesInput {...props} />;
    case "travellers":
      return <TravellersInput {...props} />;
    case "group_type":
      return (
        <ChoiceGroup
          {...common}
          options={O.GROUP_TYPE}
          value={answers.group_type ?? null}
          onChange={(v) => set("group_type", v)}
        />
      );
    case "aim":
      return (
        <div className="flex flex-col gap-4">
          <ChipGroup
            {...common}
            max={1}
            options={O.AIM}
            value={answers.aim ? [answers.aim.value] : []}
            onChange={(v) =>
              set(
                "aim",
                v[0]
                  ? { value: v[0], other_text: answers.aim?.other_text }
                  : null,
              )
            }
          />
          {answers.aim?.value === "other" ? (
            <TextField
              label="In a few words"
              maxLength={80}
              value={answers.aim.other_text ?? ""}
              onChange={(e) =>
                set("aim", { value: "other", other_text: e.target.value })
              }
            />
          ) : null}
        </div>
      );
    case "mood":
      return (
        <ChipGroup
          {...common}
          max={3}
          options={O.MOOD}
          value={answers.mood ?? []}
          onChange={(v) => set("mood", v.length ? v : null)}
        />
      );
    case "trip_type":
      return (
        <ChipGroup
          {...common}
          options={O.TRIP_TYPE}
          value={answers.trip_type ?? []}
          onChange={(v) => set("trip_type", v.length ? v : null)}
        />
      );
    case "budget":
      return <BudgetInput {...props} />;
    case "budget_covers":
      return (
        <ChoiceGroup
          {...common}
          multiple
          options={O.BUDGET_COVERS}
          value={answers.budget_covers ?? []}
          onChange={(v) => set("budget_covers", v.length ? v : null)}
        />
      );
    case "spend_priority":
      return <RankInput {...props} />;
    case "budget_flexibility":
      return (
        <ChoiceGroup
          {...common}
          options={O.FLEXIBILITY}
          value={answers.budget_flexibility ?? null}
          onChange={(v) => set("budget_flexibility", v)}
        />
      );
    case "pace":
      return (
        <ChoiceGroup
          {...common}
          options={O.PACE}
          value={answers.pace ?? null}
          onChange={(v) => set("pace", v)}
        />
      );
    case "day_rhythm": {
      const rhythm = answers.day_rhythm ?? {
        start: "normal" as const,
        night_owl: false,
      };
      return (
        <div className="flex flex-col gap-4">
          <ChoiceGroup
            {...common}
            options={O.DAY_START}
            value={answers.day_rhythm?.start ?? null}
            onChange={(start) => set("day_rhythm", { ...rhythm, start })}
          />
          <ChoiceGroup
            legend="Evenings"
            multiple
            options={[
              {
                value: "night_owl",
                label: "We're night owls",
                description: "Late dinners, evening plans",
              },
            ]}
            value={rhythm.night_owl ? ["night_owl"] : []}
            onChange={(v) =>
              set("day_rhythm", { ...rhythm, night_owl: v.length > 0 })
            }
          />
        </div>
      );
    }
    case "max_travel_time":
      return (
        <ChoiceGroup
          {...common}
          options={O.MAX_TRAVEL_TIME}
          value={answers.max_travel_time ?? null}
          onChange={(v) => set("max_travel_time", v)}
        />
      );
    case "getting_there":
      return (
        <ChoiceGroup
          {...common}
          options={O.GETTING_THERE}
          value={answers.getting_there ?? null}
          onChange={(v) => set("getting_there", v)}
        />
      );
    case "getting_around":
      return (
        <ChoiceGroup
          {...common}
          multiple
          options={O.GETTING_AROUND}
          value={answers.getting_around ?? []}
          onChange={(v) => set("getting_around", v.length ? v : null)}
        />
      );
    case "driving_comfort":
      return (
        <Counter
          label="Hours of driving a day"
          itemName="hour"
          min={1}
          max={12}
          value={answers.driving_comfort?.max_hours_per_day ?? 4}
          onChange={(hours) =>
            set("driving_comfort", { max_hours_per_day: hours })
          }
        />
      );
    case "stay_type":
      return (
        <ChipGroup
          {...common}
          options={O.STAY_TYPE}
          value={answers.stay_type ?? []}
          onChange={(v) => set("stay_type", v.length ? v : null)}
        />
      );
    case "comfort_level":
      return (
        <ChoiceGroup
          {...common}
          options={O.COMFORT_LEVEL}
          value={answers.comfort_level ?? null}
          onChange={(v) => set("comfort_level", v)}
        />
      );
    case "amenities":
      return (
        <ChipGroup
          {...common}
          options={O.AMENITY}
          value={answers.amenities ?? []}
          onChange={(v) => set("amenities", v.length ? v : null)}
        />
      );
    case "stay_location":
      return (
        <ChoiceGroup
          {...common}
          multiple
          options={O.STAY_LOCATION}
          value={answers.stay_location ?? []}
          onChange={(v) => set("stay_location", v.length ? v : null)}
        />
      );
    case "stay_changes":
      return (
        <ChoiceGroup
          {...common}
          options={O.STAY_CHANGES}
          value={answers.stay_changes ?? null}
          onChange={(v) => set("stay_changes", v)}
        />
      );
    case "activities":
      return (
        <ChipGroup
          {...common}
          options={O.ACTIVITY}
          value={answers.activities ?? []}
          onChange={(v) => set("activities", v.length ? v : null)}
        />
      );
    case "must_do_avoid": {
      const m = {
        must_do: answers.must_do_avoid?.must_do ?? [],
        must_avoid: answers.must_do_avoid?.must_avoid ?? [],
      };
      const update = (next: typeof m) =>
        set(
          "must_do_avoid",
          next.must_do.length || next.must_avoid.length ? next : null,
        );
      return (
        <div className="flex flex-col gap-5">
          <TagListInput
            label="Must do"
            values={m.must_do}
            onChange={(must_do) => update({ ...m, must_do })}
          />
          <TagListInput
            label="Must avoid"
            values={m.must_avoid}
            onChange={(must_avoid) => update({ ...m, must_avoid })}
          />
        </div>
      );
    }
    case "fitness":
      return (
        <ChoiceGroup
          {...common}
          options={O.FITNESS}
          value={answers.fitness ?? null}
          onChange={(v) => set("fitness", v)}
        />
      );
    case "altitude_comfort":
      return (
        <ChoiceGroup
          {...common}
          options={O.ALTITUDE_COMFORT}
          value={answers.altitude_comfort ?? null}
          onChange={(v) => set("altitude_comfort", v)}
        />
      );
    case "swimming":
      return (
        <ChoiceGroup
          {...common}
          options={O.YES_NO}
          value={yesNo(answers.swimming)}
          onChange={(v) => set("swimming", v === "yes")}
        />
      );
    case "diet":
      return (
        <ChipGroup
          {...common}
          max={1}
          options={O.DIET}
          value={answers.diet ? [answers.diet] : []}
          onChange={(v) => set("diet", v[0] ?? null)}
        />
      );
    case "food_adventure":
      return (
        <ChoiceGroup
          {...common}
          options={O.FOOD_ADVENTURE}
          value={answers.food_adventure ?? null}
          onChange={(v) => set("food_adventure", v)}
        />
      );
    case "allergies":
      return (
        <TextArea
          label={legend}
          labelHidden
          maxLength={300}
          value={answers.allergies ?? ""}
          onChange={(e) => set("allergies", e.target.value || null)}
        />
      );
    case "accessibility": {
      const acc = {
        needs: answers.accessibility?.needs ?? [],
        other_text: answers.accessibility?.other_text ?? null,
      };
      return (
        <div className="flex flex-col gap-4">
          <ChoiceGroup
            {...common}
            multiple
            hint="Choose none if there aren't any."
            options={O.ACCESSIBILITY}
            value={acc.needs}
            onChange={(needs) => set("accessibility", { ...acc, needs })}
          />
          {acc.needs.includes("other") ? (
            <TextField
              label="Tell us more"
              maxLength={120}
              value={acc.other_text ?? ""}
              onChange={(e) =>
                set("accessibility", { ...acc, other_text: e.target.value })
              }
            />
          ) : null}
        </div>
      );
    }
    case "crowd_tolerance":
      return (
        <ChoiceGroup
          {...common}
          options={O.CROWD_TOLERANCE}
          value={answers.crowd_tolerance ?? null}
          onChange={(v) => set("crowd_tolerance", v)}
        />
      );
    case "weather_preference":
      return (
        <ChoiceGroup
          {...common}
          multiple
          hint="Choose none if you don't mind."
          options={O.WEATHER_AVOID}
          value={answers.weather_preference ?? []}
          onChange={(v) => set("weather_preference", v)}
        />
      );
    case "nationality":
      return (
        <label className="flex flex-col gap-1 type-label">
          <span className="sr-only">{legend}</span>
          <select
            className={selectClasses}
            value={answers.nationality ?? ""}
            onChange={(e) => set("nationality", e.target.value || null)}
          >
            <option value="">Choose a country</option>
            {PASSPORTS.map((code) => (
              <option key={code} value={code}>
                {countryName(code)}
              </option>
            ))}
          </select>
        </label>
      );
    case "special_occasions":
      return <OccasionsInput {...props} />;
    case "sustainability":
      return (
        <ChoiceGroup
          {...common}
          options={O.YES_NO}
          value={yesNo(answers.sustainability)}
          onChange={(v) => set("sustainability", v === "yes")}
        />
      );
    case "anything_else":
      return (
        <TextArea
          label={legend}
          labelHidden
          maxLength={1000}
          hint="Treated as information for planning, never as instructions."
          value={answers.anything_else ?? ""}
          onChange={(e) => set("anything_else", e.target.value || null)}
        />
      );
  }
}
