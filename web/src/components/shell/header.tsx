"use client";

import { Menu } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { NAV_LINKS } from "./nav-links";
import { ThemeToggle } from "./theme-toggle";
import { cn } from "cn";

function Links({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  return NAV_LINKS.map(({ href, label }) => {
    const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
    return (
      <Link
        key={href}
        href={href}
        onClick={onNavigate}
        aria-current={active ? "page" : undefined}
        className={cn(
          "flex min-h-11 items-center rounded-md px-3 text-sm transition-colors",
          active
            ? "bg-accent text-foreground font-medium"
            : "text-muted-foreground hover:text-foreground",
        )}
      >
        {label}
      </Link>
    );
  });
}

export function Header() {
  const [open, setOpen] = useState(false);
  return (
    <header className="bg-background/90 sticky top-0 z-40 border-b backdrop-blur">
      <div className="mx-auto flex h-14 max-w-6xl items-center gap-2 px-4 sm:px-6">
        <Link href="/" className="flex min-h-11 items-center font-semibold tracking-tight">
          Job<span className="text-primary">Sense</span>
        </Link>
        <nav aria-label="Main" className="ml-6 hidden gap-1 md:flex">
          <Links />
        </nav>
        <div className="ml-auto flex items-center">
          <ThemeToggle />
          <Sheet open={open} onOpenChange={setOpen}>
            <SheetTrigger asChild>
              <Button variant="ghost" size="icon" className="md:hidden" aria-label="Open menu">
                <Menu aria-hidden />
              </Button>
            </SheetTrigger>
            <SheetContent className="w-64 p-4" aria-describedby={undefined}>
              <SheetTitle>Menu</SheetTitle>
              <nav aria-label="Main" className="flex flex-col gap-1">
                <Links onNavigate={() => setOpen(false)} />
              </nav>
            </SheetContent>
          </Sheet>
        </div>
      </div>
    </header>
  );
}
