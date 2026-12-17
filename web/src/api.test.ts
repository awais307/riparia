import { afterEach, expect, it, vi } from "vitest";
import { api } from "./api";

afterEach(() => vi.unstubAllGlobals());

it("facilitator calls send JSON and the token together", async () => {
  const fetchMock = vi.fn(async () => new Response("{}"));
  vi.stubGlobal("fetch", fetchMock);
  await api.openPeriod("RIP-0001", "secret", 1);
  const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
  expect(init.headers).toEqual({ "Content-Type": "application/json", "X-Facilitator-Token": "secret" });
});
