"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export type NavItem = { href: string; label: string; exact?: boolean };

/** Os atalhos da empresa. O lugar em que a pessoa está fica marcado para quem lê a tela e para quem a vê. */
export function NavLinks({ items }: { items: NavItem[] }) {
  const path = usePathname();
  return (
    <>
      {items.map((item) => {
        const here = item.exact ? path === item.href : path === item.href || path.startsWith(item.href + "/");
        return (
          <Link key={item.href} href={item.href} prefetch={false} aria-current={here ? "page" : undefined}>
            {item.label}
          </Link>
        );
      })}
    </>
  );
}
