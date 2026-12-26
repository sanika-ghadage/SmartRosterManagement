import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { LoginPage } from "../pages/LoginPage";
import { ToastProvider } from "../contexts/ToastContext";

const loginMock = vi.fn();

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    user: null,
    token: null,
    isLoading: false,
    isManager: false,
    isAdmin: false,
    login: loginMock,
    logout: vi.fn(),
  }),
}));

describe("LoginPage", () => {
  it("renders login form and validates required fields", async () => {
    render(
      <MemoryRouter>
        <ToastProvider>
          <LoginPage />
        </ToastProvider>
      </MemoryRouter>
    );

    expect(screen.getByText("Smart Roster Management System")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));
    await waitFor(() => {
      expect(screen.getByText("Enter a valid email address")).toBeInTheDocument();
    });
  });

  it("quick fills Ops Manager demo credentials and submits", async () => {
    loginMock.mockResolvedValueOnce(undefined);
    render(
      <MemoryRouter>
        <ToastProvider>
          <LoginPage />
        </ToastProvider>
      </MemoryRouter>
    );

    fireEvent.click(screen.getByRole("button", { name: "Ops Manager" }));
    expect(screen.getByLabelText("Email Address")).toHaveValue("ops@smartroster.app");
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));
    await waitFor(() => {
      expect(loginMock).toHaveBeenCalledWith("ops@smartroster.app", "OpsManager@123");
    });
  });
});
