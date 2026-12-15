import { describe, expect, it } from "vitest";
import { countryName, formatSalaryRange } from "@/lib/format";

describe("formatSalaryRange", () => {
  it("returns null without a currency or amounts", () => {
    expect(formatSalaryRange(null, "en")).toBeNull();
    expect(formatSalaryRange({ min: 10, max: 20, currency: null, period: null }, "en")).toBeNull();
    expect(formatSalaryRange({ min: null, max: null, currency: "EUR", period: null }, "en")).toBeNull();
  });

  it("formats a range in the job's currency", () => {
    const text = formatSalaryRange({ min: 50, max: 60, currency: "EUR", period: "hour" }, "en")!;
    expect(text).toContain("€");
    expect(text).toMatch(/50.*60/);
  });

  it("uses compact notation for large annual figures", () => {
    expect(formatSalaryRange({ min: 120000, max: 150000, currency: "USD", period: "year" }, "en")).toMatch(/K/);
  });
});

describe("countryName", () => {
  it("localises region names", () => {
    expect(countryName("DE", "de")).toBe("Deutschland");
    expect(countryName(null, "en")).toBeNull();
  });
});

describe("formatSalaryRange with bad data", () => {
  it("returns null instead of throwing on an invalid currency code", () => {
    expect(formatSalaryRange({ min: 10, max: 20, currency: "X$1", period: "year" }, "en")).toBeNull();
  });
});
