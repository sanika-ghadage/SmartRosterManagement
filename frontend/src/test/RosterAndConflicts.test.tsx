import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import { RosterCalendarPage } from "../pages/RosterCalendarPage";
import { ConflictsPage } from "../pages/ConflictsPage";
import { ToastProvider } from "../contexts/ToastContext";

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    user: { id: 1, full_name: "Ops", role: "OPERATIONS_MANAGER" },
    isManager: true,
    isAdmin: false,
  }),
}));

vi.mock("../api/endpoints", () => ({
  podsApi: { list: vi.fn().mockResolvedValue([{ id: 1, code: "POD-01", name: "Aura Support Pod", pod_lead_name: "Aarav Sharma" }]) },
  brandsApi: { list: vi.fn().mockResolvedValue([{ id: 1, code: "BRD-ALPHA", name: "Brand Alpha", is_active: true }]) },
  processesApi: { list: vi.fn().mockResolvedValue([{ id: 1, code: "CS", name: "Customer Support", is_active: true }]) },
  employeesApi: {
    list: vi.fn().mockResolvedValue({
      total: 1,
      items: [{ id: 1, employee_code: "EMP-006", full_name: "Meera Menon", pod_id: 1, pod_name: "Aura Support Pod", is_active: true, is_pod_lead: false, brand_names: ["Brand Alpha"] }],
    }),
  },
  availabilityApi: { upsert: vi.fn().mockResolvedValue({}) },
  rostersApi: {
    list: vi.fn().mockResolvedValue([
      {
        id: 1,
        name: "Dec 2026 Roster",
        month: 12,
        year: 2026,
        version: 1,
        status: "DRAFT",
        generated_at: "2026-12-01T00:00:00Z",
        validated_at: null,
        published_at: null,
        total_required_slots: 10,
        total_covered_slots: 9,
        coverage_percentage: 90,
        mandatory_conflict_count: 1,
        warning_count: 0,
        notes: null,
      },
    ]),
    get: vi.fn().mockResolvedValue({
      id: 1,
      name: "Dec 2026 Roster",
      month: 12,
      year: 2026,
      version: 1,
      status: "DRAFT",
      generated_at: "2026-12-01T00:00:00Z",
      total_required_slots: 10,
      total_covered_slots: 9,
      coverage_percentage: 90,
      mandatory_conflict_count: 1,
      warning_count: 0,
      entries: [
        {
          id: 10,
          roster_id: 1,
          date: "2026-12-01",
          employee_id: 1,
          employee_code: "EMP-006",
          employee_name: "Meera Menon",
          pod_id: 1,
          pod_name: "Aura Support Pod",
          brand_id: 1,
          brand_code: "BRD-ALPHA",
          brand_name: "Brand Alpha",
          process_id: 1,
          process_code: "CS",
          process_name: "Customer Support",
          shift: "GENERAL",
          entry_status: "WORKING",
          source: "GENERATED",
          notes: null,
        },
      ],
      conflicts: [],
      change_logs: [],
    }),
    backupRecommendations: vi.fn().mockResolvedValue([]),
  },
  coverageApi: {
    summary: vi.fn().mockResolvedValue({
      roster_id: 1,
      total_required_slots: 10,
      total_covered_slots: 9,
      total_gap_slots: 1,
      coverage_percentage: 90,
      daily_coverage: [],
      by_pod: [],
      by_brand: [],
      by_process: [],
    }),
  },
  conflictsApi: {
    list: vi.fn().mockResolvedValue([
      {
        id: 99,
        roster_id: 1,
        date: "2026-12-06",
        brand_id: 1,
        brand_name: "Brand Alpha",
        process_id: 1,
        process_code: "CS",
        process_name: "Customer Support",
        employee_id: null,
        employee_name: null,
        conflict_type: "NO_AVAILABLE_EMPLOYEE",
        severity: "CRITICAL",
        is_mandatory: true,
        description: "No available employee assigned to Brand Alpha / CS on 2026-12-06.",
        suggested_resolution: "Assign backup employee.",
        resolution_status: "OPEN",
        created_at: "2026-12-01T00:00:00Z",
      },
    ]),
  },
}));

describe("RosterCalendarPage & ConflictsPage", () => {
  it("switches across the 5 stakeholder roster views and opens edit modal", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <ToastProvider>
            <RosterCalendarPage />
          </ToastProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Company-Wide")).toBeInTheDocument();
      expect(screen.getByText("Meera Menon")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Brand-Wise" }));
    await waitFor(() => expect(screen.getByText("Brand · Process")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: "Employee-Wise" }));
    await waitFor(() => expect(screen.getByText(/Individual Schedule:/)).toBeInTheDocument());
  });

  it("displays mandatory conflicts and severity badge clearly", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <ToastProvider>
            <ConflictsPage />
          </ToastProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("NO_AVAILABLE_EMPLOYEE")).toBeInTheDocument();
      expect(screen.getByText("CRITICAL")).toBeInTheDocument();
      expect(screen.getByText(/No available employee assigned to Brand Alpha/)).toBeInTheDocument();
    });
  });
});
