/**
 * Client-side providers (TanStack Query, sign-in gate).
 * Wrapped around the whole app in app/layout.tsx.
 */
"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { AuthGate } from "@/components/auth/auth-gate";

export function Providers({ children }: { children: ReactNode }) {
  // `useState` ensures the client is created once per browser tab,
  // not once per render.
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            // Catalog data (companies, roles) changes rarely.
            // Cache responses for 5 minutes before considering them stale.
            staleTime: 5 * 60 * 1000,
            // Don't retry failed requests automatically in dev — fail loud.
            retry: 1,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      <AuthGate>{children}</AuthGate>
    </QueryClientProvider>
  );
}
