import Link from "next/link";

/** There's no logo yet (design README): the name, set in plain type. */
export function AppHeader() {
  return (
    <header className="border-b border-line bg-surface-card">
      <div className="mx-auto flex max-w-3xl items-center px-4 py-3">
        <Link href="/" className="type-h3 text-ink">
          Safarnaksha
        </Link>
      </div>
    </header>
  );
}
