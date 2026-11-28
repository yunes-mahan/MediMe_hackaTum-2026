"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { adminLink } from "@/lib/admin-tabs";

const ROLE_LABEL = { student: "Student", tutor: "Tutor", admin: "Admin" } as const;

/** Header: who is signed in, admin link, account, sign out. Nothing when signed out. */
export function UserMenu() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000, retry: false });
  if (!me.data) return null;
  // Named after what this person may open (e.g. "Videos" for a video editor).
  const admin = adminLink(me.data);
  const signOut = async () => {
    await api.logout().catch(() => undefined);
    queryClient.clear();
    router.replace("/login");
  };

  return (
    <div className="flex items-center gap-4 text-sm">
      {admin && (
        <Link href={admin.href} className="text-muted-foreground transition-colors hover:text-foreground">
          {admin.label}
        </Link>
      )}
      <Link href="/account" className="text-muted-foreground transition-colors hover:text-foreground" title={ROLE_LABEL[me.data.role]}>
        {me.data.name}
      </Link>
      <button type="button" onClick={() => void signOut()} className="text-muted-foreground transition-colors hover:text-foreground">
        Sign out
      </button>
    </div>
  );
}
