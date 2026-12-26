import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import { SettingsPage } from "../pages/SettingsPage";
import { AssignmentsPage } from "../pages/AssignmentsPage";
import { LeavesPage } from "../pages/LeavesPage";
import { ToastProvider } from "../contexts/ToastContext";

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    user: { id: 1, email: "ops@smartroster.app", full_name: "Ops Manager", role: "OPERATIONS_MANAGER" },
    isManager: true,
    isAdmin: false,
  }),
}));

vi.mock("../api/endpoints", () => ({
  authApi: { listUsers: vi.fn().mockResolvedValue([]), changePassword: vi.fn() },
  brandsApi: { list: vi.fn().mockResolvedValue([{ id: 1, code: "BRD-ALPHA", name: "Brand Alpha", staffing_model: "SINGLE_RESOURCE", is_active: true }]) },
  processesApi: { list: vi.fn().mockResolvedValue([{ id: 1, code: "CS", name: "Customer Support", is_active: true }]) },
  employeesApi: {
    list: vi.fn().mockResolvedValue({
      total: 1,
      items: [{ id: 1, employee_code: "EMP-006", full_name: "Meera Menon", pod_name: "Aura Support Pod", is_active: true }],
    }),
  },
  operatingRulesApi: {
    list: vi.fn().mockResolvedValue([
      {
        id: 1,
        brand_id: 1,
        brand_code: "BRD-GAMMA",
        brand_name: "Brand Gamma",
        process_id: 1,
        process_code: "CS",
        process_name: "Customer Support",
        calendar_type: "DAILY_NO_HOLIDAYS",
        operating_weekdays: [0, 1, 2, 3, 4, 5, 6],
        operate_on_holidays: false,
        min_staffing_default: 2,
        weekday_min_staffing: { "0": 2, "6": 1 },
        default_shift: "GENERAL",
        notes: "",
        is_active: true,
      },
    ]),
    update: vi.fn().mockResolvedValue({}),
  },
  availabilityApi: {
    list: vi.fn().mockResolvedValue([]),
    listWeeklyOffRules: vi.fn().mockResolvedValue([
      {
        id: 1,
        employee_id: 1,
        employee_code: "EMP-006",
        employee_name: "Meera Menon",
        preferred_day: 6,
        secondary_day: 5,
        fixed_day_off: null,
        days_off_per_week: 1,
        pattern: "COVERAGE_FIRST",
        effective_from: "2025-05-01",
        notes: null,
      },
    ]),
    upsertWeeklyOffRule: vi.fn().mockResolvedValue({}),
    upsert: vi.fn().mockResolvedValue({}),
    remove: vi.fn().mockResolvedValue({}),
  },
  assignmentsApi: {
    list: vi.fn().mockResolvedValue([
      {
        id: 101,
        employee_id: 1,
        employee_code: "EMP-006",
        employee_name: "Meera Menon",
        pod_name: "Aura Support Pod",
        brand_id: 1,
        brand_code: "BRD-ALPHA",
        brand_name: "Brand Alpha",
        process_id: 1,
        process_code: "CS",
        process_name: "Customer Support",
        shift: "GENERAL",
        effective_start_date: "2026-01-01",
        effective_end_date: null,
        status: "ACTIVE",
        responsibility_type: "PRIMARY",
      },
    ]),
    create: vi.fn().mockResolvedValue({}),
    update: vi.fn().mockResolvedValue({}),
    remove: vi.fn().mockResolvedValue({}),
  },
  leavesApi: {
    list: vi.fn().mockResolvedValue([
      {
        id: 1,
        employee_id: 1,
        employee_code: "EMP-006",
        employee_name: "Meera Menon",
        pod_name: "Aura Support Pod",
        leave_type: "PLANNED",
        start_date: "2026-12-10",
        end_date: "2026-12-11",
        days_count: 2,
        reason: "Trip",
        status: "APPROVED",
        approved_by_name: "Ops Manager",
      },
    ]),
    listCompOffs: vi.fn().mockResolvedValue([]),
  },
}));

describe("Settings, Assignments & Leave Calendar UI additions", () => {
  it("opens weekday min staffing editor and weekly-off rules tab in SettingsPage", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <ToastProvider>
            <SettingsPage />
          </ToastProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );

    await waitFor(() => expect(screen.getByText("Brand Gamma")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Edit rule BRD-GAMMA CS" }));
    expect(screen.getByLabelText("Min staffing Monday")).toHaveValue(2);
    expect(screen.getByLabelText("Min staffing Sunday")).toHaveValue(1);
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    fireEvent.click(screen.getByRole("button", { name: /Weekly-Off Rules/ }));
    await waitFor(() => expect(screen.getByText("COVERAGE_FIRST")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Edit weekly off EMP-006" }));
    expect(screen.getByText(/Edit Weekly-Off Rule: Meera Menon/)).toBeInTheDocument();
  });

  it("opens inline Edit Assignment modal in AssignmentsPage", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <ToastProvider>
            <AssignmentsPage />
          </ToastProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );

    await waitFor(() => expect(screen.getByText("Meera Menon")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Edit assignment 101" }));
    expect(screen.getByText("Edit Assignment: Meera Menon")).toBeInTheDocument();
  });

  it("renders monthly Leave Calendar grid in LeavesPage", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <ToastProvider>
            <LeavesPage />
          </ToastProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: "Leave Calendar" }));
    await waitFor(() => expect(screen.getByText("Approved (blocks)")).toBeInTheDocument());
    expect(screen.getByText("Pending (warning)")).toBeInTheDocument();
  });
});
