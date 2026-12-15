import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RoleChoice } from "@/components/forms/role-choice";
import { safeNext } from "@/lib/auth";
import { loginSchema, registerSchema } from "@/lib/schemas";
import { renderIntl } from "./render";

const valid = { full_name: "Jane Doe", email: "jane@example.com", password: "violet-orbit-tamarind-42", accept: true };

describe("registerSchema", () => {
  it("accepts a valid registration", () => {
    expect(registerSchema.safeParse(valid).success).toBe(true);
  });

  it("rejects a 9-character password", () => {
    const result = registerSchema.safeParse({ ...valid, password: "123456789" });
    expect(result.success).toBe(false);
    expect(result.error?.issues[0].path).toEqual(["password"]);
    expect(result.error?.issues[0].message).toBe("passwordTooShort");
  });

  it("rejects a malformed email", () => {
    const result = registerSchema.safeParse({ ...valid, email: "jane@" });
    expect(result.error?.issues[0].message).toBe("emailInvalid");
  });

  it("requires accepting the terms", () => {
    expect(registerSchema.safeParse({ ...valid, accept: false }).success).toBe(false);
  });

  it("login only needs a password to be present", () => {
    expect(loginSchema.safeParse({ email: "a@b.io", password: "x" }).success).toBe(true);
  });
});

describe("safeNext", () => {
  it.each([
    ["/candidate/profile", "/candidate/profile"],
    ["/jobs?q=go", "/jobs?q=go"],
    ["//evil.com", null],
    ["https://evil.com", null],
    ["/\\evil.com", null],
    ["javascript:alert(1)", null],
    [null, null],
  ])("%s → %s", (input, expected) => {
    expect(safeNext(input)).toBe(expected);
  });
});

describe("RoleChoice", () => {
  it("offers both roles and reports the choice", () => {
    const onChoose = vi.fn();
    renderIntl(<RoleChoice onChoose={onChoose} />);
    expect(screen.getByRole("heading", { name: "What brings you to JobOrbit AI?" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /I'm hiring/ }));
    expect(onChoose).toHaveBeenCalledWith("employer");
    fireEvent.click(screen.getByRole("button", { name: /looking for a job/ }));
    expect(onChoose).toHaveBeenCalledWith("candidate");
  });
});
