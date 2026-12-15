import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DeleteAccount } from "@/components/profile/delete-account";
import { EntryList } from "@/components/profile/entry-list";
import { TagInput } from "@/components/profile/tag-input";
import { renderIntl } from "./render";

vi.mock("@/i18n/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }) }));

describe("EntryList", () => {
  it("adds and removes experience entries", () => {
    const onChange = vi.fn();
    const { rerender } = renderIntl(
      <EntryList kind="experience" entries={[]} onChange={onChange} />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Add experience" }));
    expect(onChange).toHaveBeenLastCalledWith([{ title: "", company: "", location: "", start: "", end: "", current: false, description: "" }]);

    const two = [
      { title: "Dev", company: "A", location: "", start: "", end: "", current: false, description: "" },
      { title: "Lead", company: "B", location: "", start: "", end: "", current: true, description: "" },
    ];
    rerender(<EntryList kind="experience" entries={two} onChange={onChange} />);
    fireEvent.click(screen.getAllByRole("button", { name: "Remove" })[0]);
    expect(onChange).toHaveBeenLastCalledWith([two[1]]);
  });
});

describe("TagInput", () => {
  it("adds on Enter, ignores duplicates case-insensitively and removes", () => {
    const onChange = vi.fn();
    const { rerender } = renderIntl(<TagInput label="Skills" values={["Python"]} onChange={onChange} />);
    const input = screen.getByLabelText("Skills");
    fireEvent.change(input, { target: { value: "python" } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.change(input, { target: { value: "FastAPI" } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onChange).toHaveBeenLastCalledWith(["Python", "FastAPI"]);
    rerender(<TagInput label="Skills" values={["Python", "FastAPI"]} onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Remove Python" }));
    expect(onChange).toHaveBeenLastCalledWith(["FastAPI"]);
  });
});

describe("DeleteAccount", () => {
  it("only enables deletion once the password is typed", () => {
    renderIntl(<DeleteAccount />);
    fireEvent.click(screen.getByRole("button", { name: "Delete account" }));
    const confirm = screen.getByRole("button", { name: "Permanently delete my account" });
    expect(confirm).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Your password"), { target: { value: "secret-pass-1" } });
    expect(confirm).toBeEnabled();
  });
});
