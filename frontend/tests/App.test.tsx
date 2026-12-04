import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import App from "../src/App";

describe("App smoke", () => {
  it("renders the Detective AI heading", () => {
    render(<App />);
    const heading = screen.getByRole("heading", { name: "Detective AI" });
    expect(heading).toBeTruthy();
  });
});
