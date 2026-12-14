/** Holds the page's shape while client-only content loads (design: never a blank screen). */
export function PageSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Loading"
      className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-4 py-8"
    >
      <span className="h-2.5 w-full animate-pulse rounded-pill bg-surface-sunken" />
      <span className="h-8 w-2/3 animate-pulse rounded-sm bg-surface-sunken" />
      <span className="h-28 w-full animate-pulse rounded-lg bg-surface-sunken" />
      <span className="h-28 w-full animate-pulse rounded-lg bg-surface-sunken" />
    </div>
  );
}
