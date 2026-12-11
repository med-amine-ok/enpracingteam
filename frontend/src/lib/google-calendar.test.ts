import { describe, expect, it } from "vitest";
import { googleCalendarAllDayUrl } from "./google-calendar";

describe("googleCalendarAllDayUrl", () => {
  it("makes an all-day event ending the next day, across a month end", () => {
    const url = new URL(googleCalendarAllDayUrl({ title: "EV27-001 · Frame", day: "2026-12-31", details: "x" }));
    expect(url.origin).toBe("https://calendar.google.com");
    expect(url.searchParams.get("action")).toBe("TEMPLATE");
    expect(url.searchParams.get("dates")).toBe("20261231/20270101");
    expect(url.searchParams.get("text")).toBe("EV27-001 · Frame");
  });
});
