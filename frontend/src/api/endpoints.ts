import { apiClient } from "./client";
import type {
  Assignment,
  BackupRecommendation,
  Brand,
  CompOff,
  CoverageSummary,
  DashboardAnalytics,
  DashboardSummary,
  Employee,
  EmployeeAvailability,
  Holiday,
  LeaveRequest,
  ManualEditImpact,
  OperatingRule,
  PaginatedResponse,
  Pod,
  Process,
  RegenerateAffectedResponse,
  RosterDetail,
  RosterEntryStatus,
  RosterSummary,
  SchedulingConflict,
  TokenResponse,
  User,
  WeeklyOffRule,
} from "../types";

export const authApi = {
  login: async (email: string, password: string): Promise<TokenResponse> => {
    const { data } = await apiClient.post<TokenResponse>("/auth/login", { email, password });
    return data;
  },
  me: async (): Promise<User> => {
    const { data } = await apiClient.get<User>("/auth/me");
    return data;
  },
  listUsers: async (): Promise<User[]> => {
    const { data } = await apiClient.get<User[]>("/auth/users");
    return data;
  },
  createUser: async (payload: Partial<User> & { password: string }): Promise<User> => {
    const { data } = await apiClient.post<User>("/auth/users", payload);
    return data;
  },
  changePassword: async (current_password: string, new_password: string) => {
    const { data } = await apiClient.post("/auth/change-password", { current_password, new_password });
    return data;
  },
};

export const dashboardApi = {
  summary: async (rosterId?: number): Promise<DashboardSummary> => {
    const { data } = await apiClient.get<DashboardSummary>("/dashboard/summary", {
      params: rosterId ? { roster_id: rosterId } : undefined,
    });
    return data;
  },
  analytics: async (rosterId?: number): Promise<DashboardAnalytics> => {
    const { data } = await apiClient.get<DashboardAnalytics>("/dashboard/analytics", {
      params: rosterId ? { roster_id: rosterId } : undefined,
    });
    return data;
  },
};

export const employeesApi = {
  list: async (params?: Record<string, any>): Promise<PaginatedResponse<Employee>> => {
    const { data } = await apiClient.get<PaginatedResponse<Employee>>("/employees", { params });
    return data;
  },
  get: async (id: number): Promise<Employee> => {
    const { data } = await apiClient.get<Employee>(`/employees/${id}`);
    return data;
  },
  create: async (payload: Record<string, any>): Promise<Employee> => {
    const { data } = await apiClient.post<Employee>("/employees", payload);
    return data;
  },
  update: async (id: number, payload: Record<string, any>): Promise<Employee> => {
    const { data } = await apiClient.put<Employee>(`/employees/${id}`, payload);
    return data;
  },
  remove: async (id: number): Promise<{ action: string; message: string }> => {
    const { data } = await apiClient.delete(`/employees/${id}`);
    return data;
  },
};

export const podsApi = {
  list: async (): Promise<Pod[]> => {
    const { data } = await apiClient.get<Pod[]>("/pods");
    return data;
  },
  create: async (payload: Record<string, any>): Promise<Pod> => {
    const { data } = await apiClient.post<Pod>("/pods", payload);
    return data;
  },
  update: async (id: number, payload: Record<string, any>): Promise<Pod> => {
    const { data } = await apiClient.put<Pod>(`/pods/${id}`, payload);
    return data;
  },
  remove: async (id: number) => {
    const { data } = await apiClient.delete(`/pods/${id}`);
    return data;
  },
};

export const brandsApi = {
  list: async (): Promise<Brand[]> => {
    const { data } = await apiClient.get<Brand[]>("/brands");
    return data;
  },
  create: async (payload: Record<string, any>): Promise<Brand> => {
    const { data } = await apiClient.post<Brand>("/brands", payload);
    return data;
  },
  update: async (id: number, payload: Record<string, any>): Promise<Brand> => {
    const { data } = await apiClient.put<Brand>(`/brands/${id}`, payload);
    return data;
  },
  remove: async (id: number) => {
    const { data } = await apiClient.delete(`/brands/${id}`);
    return data;
  },
};

export const processesApi = {
  list: async (): Promise<Process[]> => {
    const { data } = await apiClient.get<Process[]>("/processes");
    return data;
  },
  create: async (payload: Record<string, any>): Promise<Process> => {
    const { data } = await apiClient.post<Process>("/processes", payload);
    return data;
  },
  update: async (id: number, payload: Record<string, any>): Promise<Process> => {
    const { data } = await apiClient.put<Process>(`/processes/${id}`, payload);
    return data;
  },
  remove: async (id: number) => {
    const { data } = await apiClient.delete(`/processes/${id}`);
    return data;
  },
};

export const assignmentsApi = {
  list: async (params?: Record<string, any>): Promise<Assignment[]> => {
    const { data } = await apiClient.get<Assignment[]>("/assignments", { params });
    return data;
  },
  create: async (payload: Record<string, any>): Promise<Assignment> => {
    const { data } = await apiClient.post<Assignment>("/assignments", payload);
    return data;
  },
  update: async (id: number, payload: Record<string, any>): Promise<Assignment> => {
    const { data } = await apiClient.put<Assignment>(`/assignments/${id}`, payload);
    return data;
  },
  remove: async (id: number) => {
    const { data } = await apiClient.delete(`/assignments/${id}`);
    return data;
  },
};

export const operatingRulesApi = {
  list: async (params?: Record<string, any>): Promise<OperatingRule[]> => {
    const { data } = await apiClient.get<OperatingRule[]>("/operating-rules", { params });
    return data;
  },
  create: async (payload: Record<string, any>): Promise<OperatingRule> => {
    const { data } = await apiClient.post<OperatingRule>("/operating-rules", payload);
    return data;
  },
  update: async (id: number, payload: Record<string, any>): Promise<OperatingRule> => {
    const { data } = await apiClient.put<OperatingRule>(`/operating-rules/${id}`, payload);
    return data;
  },
  remove: async (id: number) => {
    const { data } = await apiClient.delete(`/operating-rules/${id}`);
    return data;
  },
};

export const availabilityApi = {
  list: async (params?: Record<string, any>): Promise<EmployeeAvailability[]> => {
    const { data } = await apiClient.get<EmployeeAvailability[]>("/availability", { params });
    return data;
  },
  upsert: async (payload: Record<string, any>): Promise<EmployeeAvailability> => {
    const { data } = await apiClient.post<EmployeeAvailability>("/availability", payload);
    return data;
  },
  remove: async (id: number) => {
    const { data } = await apiClient.delete(`/availability/${id}`);
    return data;
  },
  listWeeklyOffRules: async (): Promise<WeeklyOffRule[]> => {
    const { data } = await apiClient.get<WeeklyOffRule[]>("/availability/weekly-off-rules");
    return data;
  },
  upsertWeeklyOffRule: async (payload: Record<string, any>): Promise<WeeklyOffRule> => {
    const { data } = await apiClient.post<WeeklyOffRule>("/availability/weekly-off-rules", payload);
    return data;
  },
};

export const leavesApi = {
  list: async (params?: Record<string, any>): Promise<LeaveRequest[]> => {
    const { data } = await apiClient.get<LeaveRequest[]>("/leaves", { params });
    return data;
  },
  create: async (payload: Record<string, any>): Promise<LeaveRequest> => {
    const { data } = await apiClient.post<LeaveRequest>("/leaves", payload);
    return data;
  },
  approve: async (id: number): Promise<LeaveRequest> => {
    const { data } = await apiClient.put<LeaveRequest>(`/leaves/${id}/approve`);
    return data;
  },
  reject: async (id: number, rejection_reason?: string): Promise<LeaveRequest> => {
    const { data } = await apiClient.put<LeaveRequest>(`/leaves/${id}/reject`, { rejection_reason });
    return data;
  },
  cancel: async (id: number): Promise<LeaveRequest> => {
    const { data } = await apiClient.put<LeaveRequest>(`/leaves/${id}/cancel`);
    return data;
  },
  listCompOffs: async (employee_id?: number): Promise<CompOff[]> => {
    const { data } = await apiClient.get<CompOff[]>("/leaves/comp-offs", {
      params: employee_id ? { employee_id } : undefined,
    });
    return data;
  },
  createCompOff: async (payload: Record<string, any>): Promise<CompOff> => {
    const { data } = await apiClient.post<CompOff>("/leaves/comp-offs", payload);
    return data;
  },
  updateCompOff: async (id: number, payload: Record<string, any>): Promise<CompOff> => {
    const { data } = await apiClient.put<CompOff>(`/leaves/comp-offs/${id}`, payload);
    return data;
  },
};

export const holidaysApi = {
  list: async (params?: { year?: number; month?: number }): Promise<Holiday[]> => {
    const { data } = await apiClient.get<Holiday[]>("/holidays", { params });
    return data;
  },
  create: async (payload: Record<string, any>): Promise<Holiday> => {
    const { data } = await apiClient.post<Holiday>("/holidays", payload);
    return data;
  },
  update: async (id: number, payload: Record<string, any>): Promise<Holiday> => {
    const { data } = await apiClient.put<Holiday>(`/holidays/${id}`, payload);
    return data;
  },
  remove: async (id: number) => {
    const { data } = await apiClient.delete(`/holidays/${id}`);
    return data;
  },
};

export const rostersApi = {
  list: async (params?: Record<string, any>): Promise<RosterSummary[]> => {
    const { data } = await apiClient.get<RosterSummary[]>("/rosters", { params });
    return data;
  },
  generate: async (payload: {
    month: number;
    year: number;
    name?: string;
    notes?: string;
    respect_max_weekly_days?: boolean;
  }): Promise<RosterSummary> => {
    const { data } = await apiClient.post<RosterSummary>("/rosters/generate", payload);
    return data;
  },
  get: async (
    id: number,
    params?: {
      pod_id?: number;
      brand_id?: number;
      process_id?: number;
      employee_id?: number;
      entry_status?: RosterEntryStatus;
    }
  ): Promise<RosterDetail> => {
    const { data } = await apiClient.get<RosterDetail>(`/rosters/${id}`, { params });
    return data;
  },
  validate: async (id: number) => {
    const { data } = await apiClient.post(`/rosters/${id}/validate`);
    return data;
  },
  publish: async (id: number): Promise<RosterSummary> => {
    const { data } = await apiClient.post<RosterSummary>(`/rosters/${id}/publish`);
    return data;
  },
  regenerateAffected: async (
    id: number,
    payload: {
      dates: string[];
      employee_id?: number;
      brand_ids?: number[];
      apply_changes?: boolean;
      auto_assign_backup?: boolean;
      reason?: string;
    }
  ): Promise<RegenerateAffectedResponse> => {
    const { data } = await apiClient.post<RegenerateAffectedResponse>(`/rosters/${id}/regenerate-affected`, payload);
    return data;
  },
  backupRecommendations: async (
    rosterId: number,
    params: { target_date: string; brand_id: number; process_id: number; shift?: string }
  ): Promise<BackupRecommendation[]> => {
    const { data } = await apiClient.get<BackupRecommendation[]>(
      `/rosters/${rosterId}/backup-recommendations`,
      { params }
    );
    return data;
  },
  addEntry: async (rosterId: number, payload: Record<string, any>): Promise<ManualEditImpact> => {
    const { data } = await apiClient.post<ManualEditImpact>(`/rosters/${rosterId}/entries`, payload);
    return data;
  },
  editEntry: async (rosterId: number, entryId: number, payload: Record<string, any>): Promise<ManualEditImpact> => {
    const { data } = await apiClient.put<ManualEditImpact>(`/rosters/${rosterId}/entries/${entryId}`, payload);
    return data;
  },
  deleteEntry: async (rosterId: number, entryId: number) => {
    const { data } = await apiClient.delete(`/rosters/${rosterId}/entries/${entryId}`);
    return data;
  },
};

export const coverageApi = {
  summary: async (rosterId?: number): Promise<CoverageSummary> => {
    const { data } = await apiClient.get<CoverageSummary>("/coverage/summary", {
      params: rosterId ? { roster_id: rosterId } : undefined,
    });
    return data;
  },
};

export const conflictsApi = {
  list: async (params?: Record<string, any>): Promise<SchedulingConflict[]> => {
    const { data } = await apiClient.get<SchedulingConflict[]>("/conflicts", { params });
    return data;
  },
  resolve: async (
    id: number,
    payload: { resolution_status: "RESOLVED" | "ACKNOWLEDGED" | "OPEN"; resolution_notes?: string }
  ): Promise<SchedulingConflict> => {
    const { data } = await apiClient.put<SchedulingConflict>(`/conflicts/${id}/resolve`, payload);
    return data;
  },
};

export const reportsApi = {
  preview: async (
    reportType: string,
    params?: { roster_id?: number; pod_id?: number; brand_id?: number }
  ): Promise<{ report_type: string; title: string; headers: string[]; rows: any[][]; total_rows: number }> => {
    const { data } = await apiClient.get(`/reports/${reportType}`, { params });
    return data;
  },
  exportFile: async (
    reportType: string,
    format: "csv" | "xlsx",
    params?: { roster_id?: number; pod_id?: number; brand_id?: number }
  ) => {
    const response = await apiClient.get(`/reports/${reportType}/export`, {
      params: { ...params, format },
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(new Blob([response.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", `smart_roster_${reportType}.${format}`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};
