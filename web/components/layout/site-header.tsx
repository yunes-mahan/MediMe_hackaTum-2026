import Link from "next/link";
import { Logo } from "@/components/layout/logo";
import { UserMenu } from "@/components/auth/user-menu";
import { NotificationBell } from "@/components/layout/notification-bell";
import { MainNav } from "@/components/layout/main-nav";

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-40 border-b bg-background/90 backdrop-blur supports-[backdrop-filter]:bg-background/75">
      <div className="mx-auto flex h-14 max-w-6xl items-center gap-6 px-6">
        <Link href="/" className="flex shrink-0 items-center gap-2 font-semibold">
          <Logo className="size-7" />
          <span className="hidden sm:inline">Interview Prep</span>
        </Link>
        <MainNav />
        <div className="ml-auto flex shrink-0 items-center gap-3">
          <NotificationBell />
          <UserMenu />
        </div>
      </div>
    </header>
  );
}
