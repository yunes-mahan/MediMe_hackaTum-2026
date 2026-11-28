"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { adminTabs } from "@/lib/admin-tabs";

/** /admin opens the first admin page the person may use. */
export default function AdminIndex() {
  const router = useRouter();
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000 });
  useEffect(() => {
    if (!me.data) return;
    router.replace(adminTabs(me.data)[0]?.href ?? "/");
  }, [me.data, router]);
  return null;
}
