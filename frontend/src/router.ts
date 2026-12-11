import { useMemo, useSyncExternalStore } from "react";

export type Route =
  | { name: "home" }
  | { name: "archive" }
  | { name: "game"; gameId: string }
  | { name: "notFound" };

export function parseRoute(pathname: string): Route {
  if (pathname === "/") return { name: "home" };
  if (pathname === "/archive" || pathname === "/archive/") return { name: "archive" };
  const match = /^\/games\/([^/]+)\/?$/.exec(pathname);
  if (match?.[1]) {
    try {
      return { name: "game", gameId: decodeURIComponent(match[1]) };
    } catch {
      return { name: "notFound" };
    }
  }
  return { name: "notFound" };
}

export function navigate(path: string): void {
  window.history.pushState(null, "", path);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener("popstate", onChange);
  return () => {
    window.removeEventListener("popstate", onChange);
  };
}

function getPathname(): string {
  return window.location.pathname;
}

export function useRoute(): Route {
  const pathname = useSyncExternalStore(subscribe, getPathname);
  return useMemo(() => parseRoute(pathname), [pathname]);
}
