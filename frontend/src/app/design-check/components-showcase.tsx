"use client";

import { Leaf, Mountain, Waves } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { ChipGroup } from "@/components/ui/chip-group";
import { ChoiceGroup } from "@/components/ui/choice-group";
import { Counter } from "@/components/ui/counter";
import { Notice } from "@/components/ui/notice";
import {
  PlaceAutocomplete,
  type PlaceRef,
} from "@/components/ui/place-autocomplete";
import { ProgressBar } from "@/components/ui/progress-bar";
import { TextArea, TextField } from "@/components/ui/text-field";

const MOODS = [
  { value: "calm", label: "Calm" },
  { value: "romantic", label: "Romantic" },
  { value: "thrilling", label: "Thrilling" },
  { value: "playful", label: "Playful" },
  { value: "rustic", label: "Rustic" },
] as const;

type Pace = "relaxed" | "balanced" | "packed";
type Mood = (typeof MOODS)[number]["value"];

/** Interactive components on the design-check page, in their main states. */
export function ComponentsShowcase() {
  const [pace, setPace] = useState<Pace | null>("balanced");
  const [styles, setStyles] = useState<string[]>(["trek"]);
  const [moods, setMoods] = useState<Mood[]>(["calm", "playful"]);
  const [adults, setAdults] = useState(2);
  const [place, setPlace] = useState<PlaceRef | null>(null);
  const [note, setNote] = useState("");

  return (
    <section
      aria-label="Components"
      className="flex flex-col gap-6 rounded-xl bg-surface-page p-4 sm:p-6"
    >
      <h2 className="type-h2">Components</h2>
      <ProgressBar
        label="Your trip"
        value={3}
        max={11}
        valueText="Question 3 of 11"
      />
      <div className="flex flex-wrap gap-2">
        <Button>Next</Button>
        <Button variant="secondary">Back</Button>
        <Button variant="tertiary">Skip</Button>
        <Button variant="delight" icon="leaf">
          Surprise me
        </Button>
        <Button loading>Saving</Button>
        <Button disabled>Unavailable</Button>
      </div>
      <ChoiceGroup
        legend="How full should each day be?"
        hint="You can change this later."
        options={[
          {
            value: "relaxed",
            label: "Relaxed",
            description: "2–3 things a day",
            icon: "leaf",
          },
          {
            value: "balanced",
            label: "Balanced",
            description: "3–4 things a day",
          },
          { value: "packed", label: "Packed", description: "As much as fits" },
        ]}
        value={pace}
        onChange={setPace}
      />
      <ChoiceGroup
        multiple
        legend="Trip style"
        options={[
          { value: "trek", label: "Trek", icon: Mountain },
          { value: "beach", label: "Beach", icon: Waves },
          { value: "nature", label: "Nature", icon: Leaf },
        ]}
        value={styles}
        onChange={setStyles}
        error="Pick at least one style."
      />
      <ChipGroup
        legend="What mood are you after?"
        hint="Pick up to 3."
        options={MOODS}
        value={moods}
        onChange={setMoods}
        max={3}
      />
      <Counter
        label="Adults"
        itemName="adult"
        hint="Age 18–59"
        min={0}
        max={20}
        value={adults}
        onChange={setAdults}
      />
      <Counter
        label="Children"
        itemName="child"
        min={0}
        max={10}
        value={0}
        onChange={() => {}}
      />
      <PlaceAutocomplete
        label="Where to?"
        kind="destination"
        value={place}
        onChange={setPlace}
        placeholder="Search a city, region or country"
      />
      <TextField label="Your name for the trip" placeholder="Spring in Spiti" />
      <TextArea
        label="Anything else we should know?"
        maxLength={1000}
        value={note}
        onChange={(event) => setNote(event.target.value)}
      />
      <Notice tone="success" title="Answers saved">
        You can come back and change them any time.
      </Notice>
      <Notice
        tone="danger"
        title="Couldn't save your answers"
        action={
          <Button variant="tertiary" size="sm">
            Try again
          </Button>
        }
      >
        Your answers are kept on this device.
      </Notice>
    </section>
  );
}
