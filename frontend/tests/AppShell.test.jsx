jest.mock("next/link", () => ({
  __esModule: true,
  default: function MockLink({ href, children, ...props }) {
    return require("react").createElement("a", { href, ...props }, children);
  },
}));

jest.mock("next/navigation", () => ({
  usePathname: () => "/",
}));

jest.mock("@/services/api", () => ({
  request: jest.fn(),
}));

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import AppShell from "@/components/AppShell";
import { request } from "@/services/api";

describe("AppShell logout", () => {
  beforeEach(() => {
    window.localStorage.clear();
    request.mockReset();
  });

  it("revokes the server token and returns to the login screen", async () => {
    window.localStorage.setItem("crm-token", "session-token");
    request.mockResolvedValueOnce({ email: "admin@example.com" }).mockResolvedValueOnce(null);

    render(
      <AppShell>
        <div>CRM dashboard</div>
      </AppShell>,
    );

    const logoutButton = await screen.findByRole("button", { name: "Log out" });
    fireEvent.click(logoutButton);

    await screen.findByText("Welcome back");
    expect(request).toHaveBeenNthCalledWith(2, "/auth/logout", { method: "POST" });
    expect(window.localStorage.getItem("crm-token")).toBeNull();
    await waitFor(() => expect(screen.queryByText("CRM dashboard")).not.toBeInTheDocument());
  });
});
