import Image from "next/image";
import Link from "next/link";
import { AuthNav } from "./AuthNav";

export function SiteHeader() {
  return (
    <header className="border-b border-line">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-5 py-4">
        <Link href="/" className="flex items-center gap-2.5 font-semibold tracking-tight">
          <Image
            src="/talk%202.svg"
            alt=""
            width={28}
            height={22}
            className="shrink-0"
          />
          <span>Talk to Twist</span>
        </Link>
        <nav aria-label="Main" className="flex items-center gap-2 sm:gap-3">
          <Link href="/" className="rounded-md px-2 py-1 text-sm hover:bg-line/50">
            Practice
          </Link>
          <AuthNav />
        </nav>
      </div>
    </header>
  );
}