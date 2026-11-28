"use client";

import { useQuery } from "@tanstack/react-query";
import { api, type Permission } from "@/lib/api";
import { can } from "@/lib/permissions";

/** may(permission, company): shows only the buttons the API would allow. */
export function useCan() {
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000 });
  return (permission: Permission, company?: string | null) => can(me.data, permission, company);
}
