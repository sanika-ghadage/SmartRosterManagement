import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import { EmployeesPage } from "../pages/EmployeesPage";
import { ToastProvider } from "../contexts/ToastContext";

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    user: { id: 1, email: "ops@smartroster.app", full_name: "Ops", role: "OPERATIONS_MANAGER" },
    isManager: true,
    isAdmin: false,
  }),
}));

vi.mock("../api/endpoints", () => ({
  podsApi: { list: vi.fn().mockResolvedValue([{ id: 1, code: "POD-01", name: "Aura Support Pod" }]) },
  brandsApi: { list: vi.fn().mockResolvedValue([{ id: 1, code: "BRD-ALPHA", name: "Brand Alpha" }]) },
  processesApi: { list: vi.fn().mockResolvedValue([{ id: 1, code: "CS", name: "Customer Support" }]) },
  employeesApi: {
    list: vi.fn().mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 200,
      pages: 1,
      items: [
        {
          id: 1,
          employee_code: "EMP-006",
          full_name: "Meera Menon",
          email: "meera@smartroster.app",
          phone: "+91 98201 10006",
          department: "Customer Experience",
          designation: "Dedicated Brand Specialist",
          pod_id: 1,
          pod_name: "Aura Support Pod",
          is_pod_lead: false,
          is_active: true,
          joining_date: "2025-05-01",
          employment_type: "FULL_TIME",
          preferred_weekly_off: 6,
          secondary_weekly_off: 5,
          max_assignments_per_day: 3,
          max_working_days_per_week: 6,
          availability_status: "AVAILABLE",
          skills: [{ process_id: 1, process_code: "CS", process_name: "Customer Support", proficiency_level: "PROFICIENT" }],
          brand_names: ["Brand Alpha"],
          process_codes: ["CS", "ACC", "NDR"],
          active_assignment_count: 3,
          created_at: "",
          updated_at: "",
        },
      ],
    }),
    create: vi.fn().mockResolvedValue({}),
    update: vi.fn().mockResolvedValue({}),
    remove: vi.fn().mockResolvedValue({ action: "DEACTIVATED", message: "Deactivated" }),
  },
}));

describe("EmployeesPage", () => {
  it("renders employee records and opens validated Add Employee modal", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <ToastProvider>
            <EmployeesPage />
          </ToastProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Meera Menon")).toBeInTheDocument();
      expect(screen.getByText("EMP-006")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Add Employee" }));
    expect(screen.getByText("Add New Employee")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Create Employee" }));
    await waitFor(() => {
      expect(screen.getByText("Full name is required")).toBeInTheDocument();
    });
  });
});
