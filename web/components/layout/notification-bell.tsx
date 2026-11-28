"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMsal } from "@azure/msal-react";
import { Popover } from "@base-ui/react/popover";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BellIcon } from "lucide-react";
import { api, type AppNotification } from "@/lib/api";
import { formatDate } from "@/lib/format";

const POLL_MS = 60_000;

function message(n: AppNotification): string {
  const who = n.actor_name ?? "A former colleague";
  const what = [n.company_name, n.role_title].filter(Boolean).join(" · ");
  const interview = what ? `${what} interview` : "interview";
  if (n.kind === "asked") return `${who} asked for your feedback on their ${interview}.`;
  if (n.kind === "answered")
    return `${who} gave feedback on your ${interview}${n.rating ? ` (${n.rating} of 5 stars)` : ""}.`;
  return `${who} declined to give feedback on your ${interview}.`;
}

function href(n: AppNotification): string {
  const id = encodeURIComponent(n.session_id);
  return n.kind === "asked" ? `/shared/${id}` : `/history/${id}#feedback`;
}

/** Header bell: unread count checked every minute and when the tab gets focus. */
export function NotificationBell() {
  const { accounts } = useMsal();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const signedIn = accounts.length > 0;

  const count = useQuery({
    queryKey: ["notifications", "unread"],
    queryFn: api.unreadNotifications,
    enabled: signedIn,
    refetchInterval: POLL_MS,
    refetchOnWindowFocus: true,
    retry: false,
  });
  const list = useQuery({
    queryKey: ["notifications", "list"],
    queryFn: api.notifications,
    enabled: signedIn && open,
  });
  const unread = count.data?.unread ?? 0;

  // Something new arrived: refresh the views it concerns.
  const previous = useRef(unread);
  useEffect(() => {
    if (unread > previous.current) {
      void queryClient.invalidateQueries({ queryKey: ["shared"] });
      void queryClient.invalidateQueries({ queryKey: ["peer-requests"] });
    }
    previous.current = unread;
  }, [unread, queryClient]);

  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["notifications"] });
  const readOne = useMutation({ mutationFn: api.markNotificationRead, onSettled: refresh });
  const readAll = useMutation({ mutationFn: api.markAllNotificationsRead, onSettled: refresh });

  if (!signedIn) return null;

  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger
        aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"}
        className="relative rounded p-1.5 text-muted-foreground transition-colors hover:text-foreground"
      >
        <BellIcon className="size-5" />
        {unread > 0 && (
          <span className="absolute -right-0.5 -top-0.5 grid min-w-4 place-items-center rounded-full bg-destructive px-1 text-[10px] font-medium leading-4 text-white">
            {unread > 9 ? "9+" : unread}
          </span>
        )}
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Positioner side="bottom" align="end" sideOffset={8} className="z-50">
          <Popover.Popup className="w-80 rounded-lg border bg-popover text-sm text-popover-foreground shadow-lg outline-none">
            <div className="flex items-center justify-between border-b px-3 py-2">
              <Popover.Title className="font-medium">Notifications</Popover.Title>
              {unread > 0 && (
                <button
                  type="button"
                  onClick={() => readAll.mutate()}
                  className="text-xs text-muted-foreground hover:text-foreground"
                >
                  Mark all as read
                </button>
              )}
            </div>
            <ul className="max-h-96 overflow-y-auto">
              {list.isLoading && <li className="p-3 text-muted-foreground">Loading…</li>}
              {list.data?.length === 0 && <li className="p-3 text-muted-foreground">Nothing yet.</li>}
              {list.data?.map((n) => (
                <li key={n.id}>
                  <button
                    type="button"
                    onClick={() => {
                      if (!n.read) readOne.mutate(n.id);
                      setOpen(false);
                      router.push(href(n));
                    }}
                    className="flex w-full gap-2 px-3 py-2 text-left hover:bg-muted/60"
                  >
                    <span
                      aria-hidden
                      className={`mt-1.5 size-2 shrink-0 rounded-full ${n.read ? "bg-transparent" : "bg-primary"}`}
                    />
                    <span>
                      <span className={n.read ? "text-muted-foreground" : undefined}>{message(n)}</span>
                      <span className="block text-xs text-muted-foreground">
                        {formatDate(n.created_at)}
                        {!n.read && <span className="sr-only"> (unread)</span>}
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
            <div className="border-t px-3 py-2">
              <Link href="/shared" onClick={() => setOpen(false)} className="text-xs text-muted-foreground hover:text-foreground">
                Feedback you were asked for
              </Link>
            </div>
          </Popover.Popup>
        </Popover.Positioner>
      </Popover.Portal>
    </Popover.Root>
  );
}
