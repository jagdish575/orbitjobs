import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ApplyButton } from "@/components/jobs/apply-button";
import { filtersToQuery, parseFilters } from "@/lib/filters";
import { renderIntl } from "./render";

describe("ApplyButton", () => {
  it("is not rendered without an application domain", () => {
    const { container } = renderIntl(<ApplyButton slug="x" domain={null} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("links through the click-tracking redirect and names the destination", () => {
    renderIntl(<ApplyButton slug="python-dev" domain="jobs.acme.io" />);
    const link = screen.getByRole("link", { name: /Apply on jobs\.acme\.io/ });
    expect(link).toHaveAttribute("href", "/api/jobs/python-dev/apply");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link.getAttribute("rel")).toContain("noopener");
  });
});

describe("filters", () => {
  it("serialises only set values and resets to page 1", () => {
    expect(filtersToQuery({ workplace: "remote", q: "", page: "3" }, { resetPage: true })).toBe("workplace=remote&page=1");
  });

  it("drops unknown keys and invalid enum values", () => {
    expect(parseFilters({ workplace: "moon", hack: "1", employment: "contract", q: "go" })).toEqual({ employment: "contract", q: "go" });
  });

  it("keeps salary only with a currency", () => {
    expect(parseFilters({ salary_min: "50000" })).toEqual({});
    expect(parseFilters({ salary_min: "50000", salary_currency: "eur" })).toEqual({ salary_min: "50000", salary_currency: "EUR" });
  });
});
