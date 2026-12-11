import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { navigate, parseRoute, useRoute } from "../src/router";
import { GAME_ID } from "./helpers";

afterEach(() => {
  window.history.replaceState(null, "", "/");
});

describe("parseRoute (T11, D12)", () => {
  it("test_t11_d12_root_is_home", () => {
    expect(parseRoute("/")).toEqual({ name: "home" });
  });

  it("test_t11_d12_games_path_resolves_game_id", () => {
    expect(parseRoute(`/games/${GAME_ID}`)).toEqual({
      name: "game",
      gameId: GAME_ID,
    });
  });

  it("test_noir_archive_route_is_parsed", () => {
    expect(parseRoute("/archive")).toEqual({ name: "archive" });
    expect(parseRoute("/archive/")).toEqual({ name: "archive" });
  });

  it.each(["/unknown", "/games", "/otra/ruta/larga"])(
    "test_t11_d12_unknown_route_%s_is_not_found",
    (pathname) => {
      expect(parseRoute(pathname)).toEqual({ name: "notFound" });
    },
  );
});

describe("navigate and useRoute (T11, D12)", () => {
  it("test_t11_d12_use_route_reads_initial_location_pathname", () => {
    window.history.replaceState(null, "", `/games/${GAME_ID}`);
    const { result } = renderHook(() => useRoute());
    expect(result.current).toEqual({ name: "game", gameId: GAME_ID });
  });

  it("test_t11_d12_navigate_pushes_state_and_updates_route", () => {
    const { result } = renderHook(() => useRoute());
    expect(result.current).toEqual({ name: "home" });
    act(() => {
      navigate(`/games/${GAME_ID}`);
    });
    expect(window.location.pathname).toBe(`/games/${GAME_ID}`);
    expect(result.current).toEqual({ name: "game", gameId: GAME_ID });
  });

  it("test_t11_d12_popstate_updates_route", () => {
    const { result } = renderHook(() => useRoute());
    act(() => {
      window.history.pushState(null, "", `/games/${GAME_ID}`);
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(result.current).toEqual({ name: "game", gameId: GAME_ID });
    act(() => {
      window.history.pushState(null, "", "/");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(result.current).toEqual({ name: "home" });
  });
});
