import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowUpDown, Eye, Pencil, Plus, Power, Search } from "lucide-react";
import { brandsApi, employeesApi, podsApi, processesApi } from "../api/endpoints";
import { extractErrorMessage } from "../api/client";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../contexts/ToastContext";
import { Badge, statusVariant } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { Modal } from "../components/ui/Modal";
import { EmptyState, LoadingSpinner } from "../components/ui/StateViews";
import type { Employee } from "../types";
import { WEEKDAYS, formatWeekday } from "../utils/formatters";

const employeeSchema = z.object({
  employee_code: z.string().min(2, "Required").max(32),
  full_name: z.string().min(2, "Full name is required").max(150),
  email: z.string().email("Valid email required"),
  phone: z.string().optional(),
  department: z.string().min(2).default("Customer Experience"),
  designation: z.string().min(2).default("CX Associate"),
  pod_id: z.string().optional(),
  joining_date: z.string().min(1, "Joining date required"),
  employment_type: z.enum(["FULL_TIME", "PART_TIME", "CONTRACT"]),
  preferred_weekly_off: z.coerce.number().min(0).max(6),
  secondary_weekly_off: z.string().optional(),
  max_assignments_per_day: z.coerce.number().min(1).max(8),
  max_working_days_per_week: z.coerce.number().min(1).max(7),
  availability_status: z.enum(["AVAILABLE", "UNAVAILABLE", "ON_LEAVE", "LIMITED"]),
});

type EmployeeForm = z.infer<typeof employeeSchema>;

export function EmployeesPage() {
  const { isManager } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [podFilter, setPodFilter] = useState("");
  const [brandFilter, setBrandFilter] = useState("");
  const [processFilter, setProcessFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [sortBy, setSortBy] = useState<"employee_code" | "full_name" | "joining_date">("employee_code");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Employee | null>(null);
  const [selectedSkills, setSelectedSkills] = useState<number[]>([]);
  const [confirmToggle, setConfirmToggle] = useState<Employee | null>(null);

  const { data: pods = [] } = useQuery({ queryKey: ["pods"], queryFn: podsApi.list });
  const { data: brands = [] } = useQuery({ queryKey: ["brands"], queryFn: brandsApi.list });
  const { data: processes = [] } = useQuery({ queryKey: ["processes"], queryFn: processesApi.list });

  const { data, isLoading } = useQuery({
    queryKey: ["employees", search, podFilter, brandFilter, processFilter, statusFilter, sortBy, sortDir],
    queryFn: () =>
      employeesApi.list({
        search: search || undefined,
        pod_id: podFilter ? Number(podFilter) : undefined,
        brand_id: brandFilter ? Number(brandFilter) : undefined,
        process_id: processFilter ? Number(processFilter) : undefined,
        is_active: statusFilter === "" ? undefined : statusFilter === "active",
        sort_by: sortBy,
        sort_dir: sortDir,
        page_size: 200,
      }),
  });

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<EmployeeForm>({ resolver: zodResolver(employeeSchema) });

  const saveMutation = useMutation({
    mutationFn: async (values: EmployeeForm) => {
      const payload = {
        ...values,
        pod_id: values.pod_id ? Number(values.pod_id) : null,
        secondary_weekly_off:
          values.secondary_weekly_off === "" || values.secondary_weekly_off === undefined
            ? null
            : Number(values.secondary_weekly_off),
        skill_process_ids: selectedSkills,
      };
      if (editing) {
        return employeesApi.update(editing.id, payload);
      }
      return employeesApi.create(payload);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["employees"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      queryClient.invalidateQueries({ queryKey: ["pods"] });
      toast.success(editing ? "Employee updated successfully" : "Employee created successfully");
      setModalOpen(false);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const toggleActiveMutation = useMutation({
    mutationFn: async (emp: Employee) => {
      if (emp.is_active) {
        return employeesApi.remove(emp.id);
      }
      await employeesApi.update(emp.id, { is_active: true });
      return { action: "REACTIVATED", message: "Employee reactivated successfully." };
    },
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["employees"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      toast.success(res.message);
      setConfirmToggle(null);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const openCreate = () => {
    setEditing(null);
    setSelectedSkills([]);
    reset({
      employee_code: "",
      full_name: "",
      email: "",
      phone: "",
      department: "Customer Experience",
      designation: "CX Associate",
      pod_id: pods[0] ? String(pods[0].id) : "",
      joining_date: new Date().toISOString().split("T")[0],
      employment_type: "FULL_TIME",
      preferred_weekly_off: 6,
      secondary_weekly_off: "",
      max_assignments_per_day: 3,
      max_working_days_per_week: 6,
      availability_status: "AVAILABLE",
    });
    setModalOpen(true);
  };

  const openEdit = (emp: Employee) => {
    setEditing(emp);
    setSelectedSkills(emp.skills.map((s) => s.process_id));
    reset({
      employee_code: emp.employee_code,
      full_name: emp.full_name,
      email: emp.email,
      phone: emp.phone || "",
      department: emp.department,
      designation: emp.designation,
      pod_id: emp.pod_id ? String(emp.pod_id) : "",
      joining_date: emp.joining_date,
      employment_type: emp.employment_type,
      preferred_weekly_off: emp.preferred_weekly_off,
      secondary_weekly_off: emp.secondary_weekly_off !== null ? String(emp.secondary_weekly_off) : "",
      max_assignments_per_day: emp.max_assignments_per_day,
      max_working_days_per_week: emp.max_working_days_per_week,
      availability_status: emp.availability_status,
    });
    setModalOpen(true);
  };

  const toggleSort = (col: "employee_code" | "full_name" | "joining_date") => {
    if (sortBy === col) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortBy(col);
      setSortDir("asc");
    }
  };

  const employees = data?.items || [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Employees</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            {data?.total ?? 0} total employees · Manage profiles, skills, pods, and weekly-off preferences
          </p>
        </div>
        {isManager && (
          <Button icon={<Plus className="h-4 w-4" />} onClick={openCreate}>
            Add Employee
          </Button>
        )}
      </div>

      {/* Filters */}
      <Card className="p-3.5">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div className="relative">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              placeholder="Search name, code, email..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-1.5 text-sm focus:border-indigo-700 focus:outline-none"
            />
          </div>
          <select
            value={podFilter}
            onChange={(e) => setPodFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          >
            <option value="">All Pods</option>
            {pods.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
          <select
            value={brandFilter}
            onChange={(e) => setBrandFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          >
            <option value="">All Brands</option>
            {brands.map((b) => (
              <option key={b.id} value={b.id}>{b.name}</option>
            ))}
          </select>
          <select
            value={processFilter}
            onChange={(e) => setProcessFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          >
            <option value="">All Processes</option>
            {processes.map((p) => (
              <option key={p.id} value={p.id}>{p.name} ({p.code})</option>
            ))}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          >
            <option value="">All Statuses</option>
            <option value="active">Active Only</option>
            <option value="inactive">Inactive Only</option>
          </select>
        </div>
      </Card>

      {/* Table */}
      <Card className="overflow-hidden">
        {isLoading ? (
          <LoadingSpinner label="Loading employees..." />
        ) : employees.length === 0 ? (
          <div className="p-6">
            <EmptyState
              title="No employees match the current filters"
              description="Try clearing your search or filter selections, or add a new employee."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase tracking-wider">
                <tr>
                  <th className="px-4 py-3 cursor-pointer" onClick={() => toggleSort("employee_code")}>
                    <span className="inline-flex items-center gap-1">ID <ArrowUpDown className="h-3 w-3" /></span>
                  </th>
                  <th className="px-4 py-3 cursor-pointer" onClick={() => toggleSort("full_name")}>
                    <span className="inline-flex items-center gap-1">Employee <ArrowUpDown className="h-3 w-3" /></span>
                  </th>
                  <th className="px-4 py-3">Pod</th>
                  <th className="px-4 py-3">Brands & Processes</th>
                  <th className="px-4 py-3">Preferred Off</th>
                  <th className="px-4 py-3">Capacity</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {employees.map((emp) => (
                  <tr key={emp.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono text-xs text-slate-600 whitespace-nowrap">
                      {emp.employee_code}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-slate-900">{emp.full_name}</span>
                        {emp.is_pod_lead && <Badge variant="navy">Pod Lead</Badge>}
                      </div>
                      <p className="text-xs text-slate-500">{emp.designation} · {emp.email}</p>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700 whitespace-nowrap">{emp.pod_name || "—"}</td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1 mb-1">
                        {emp.process_codes.length > 0 ? (
                          emp.process_codes.map((c) => (
                            <Badge key={c} variant="info">{c}</Badge>
                          ))
                        ) : (
                          emp.skills.map((s) => <Badge key={s.process_id}>{s.process_code}</Badge>)
                        )}
                      </div>
                      <p className="text-[11px] text-slate-500 truncate max-w-[220px]">
                        {emp.brand_names.length > 0 ? emp.brand_names.join(", ") : "Unassigned"}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700 whitespace-nowrap">
                      {formatWeekday(emp.preferred_weekly_off)}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600 whitespace-nowrap">
                      {emp.max_working_days_per_week}d/wk · {emp.max_assignments_per_day}/day
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <Badge variant={emp.is_active ? statusVariant(emp.availability_status) : "neutral"}>
                        {emp.is_active ? emp.availability_status : "INACTIVE"}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        <Button variant="ghost" size="sm" onClick={() => navigate(`/employees/${emp.id}`)} title="View details">
                          <Eye className="h-3.5 w-3.5" />
                        </Button>
                        {isManager && (
                          <>
                            <Button variant="ghost" size="sm" onClick={() => openEdit(emp)} title="Edit employee">
                              <Pencil className="h-3.5 w-3.5" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => setConfirmToggle(emp)}
                              title={emp.is_active ? "Deactivate employee" : "Reactivate employee"}
                            >
                              <Power className={`h-3.5 w-3.5 ${emp.is_active ? "text-rose-600" : "text-emerald-600"}`} />
                            </Button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Add / Edit Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Edit ${editing.full_name}` : "Add New Employee"}
        subtitle="Configure employee profile, pod assignment, process skills, and scheduling limits"
      >
        <form onSubmit={handleSubmit((v) => saveMutation.mutate(v))} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Employee ID *</label>
              <input
                {...register("employee_code")}
                disabled={Boolean(editing)}
                placeholder="EMP-033"
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm disabled:bg-slate-100"
              />
              {errors.employee_code && <p className="text-xs text-rose-600 mt-0.5">{errors.employee_code.message}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Full Name *</label>
              <input
                {...register("full_name")}
                placeholder="Siddhi Kulkarni"
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
              {errors.full_name && <p className="text-xs text-rose-600 mt-0.5">{errors.full_name.message}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Email *</label>
              <input
                type="email"
                {...register("email")}
                placeholder="siddhi@smartroster.app"
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
              {errors.email && <p className="text-xs text-rose-600 mt-0.5">{errors.email.message}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Phone</label>
              <input {...register("phone")} placeholder="+91 98201 10033" className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Department</label>
              <input {...register("department")} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Designation</label>
              <input {...register("designation")} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Assigned Pod</label>
              <select {...register("pod_id")} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
                <option value="">Unassigned</option>
                {pods.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Joining Date *</label>
              <input type="date" {...register("joining_date")} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Employment Type</label>
              <select {...register("employment_type")} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
                <option value="FULL_TIME">Full Time</option>
                <option value="PART_TIME">Part Time</option>
                <option value="CONTRACT">Contract</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Availability Status</label>
              <select {...register("availability_status")} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
                <option value="AVAILABLE">Available</option>
                <option value="LIMITED">Limited</option>
                <option value="ON_LEAVE">On Leave</option>
                <option value="UNAVAILABLE">Unavailable</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Preferred Weekly Off</label>
              <select {...register("preferred_weekly_off")} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
                {WEEKDAYS.map((day, idx) => (
                  <option key={day} value={idx}>{day}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Secondary Weekly Off</label>
              <select {...register("secondary_weekly_off")} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
                <option value="">None</option>
                {WEEKDAYS.map((day, idx) => (
                  <option key={day} value={idx}>{day}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Max Assignments / Day</label>
              <input type="number" min={1} max={8} {...register("max_assignments_per_day")} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Max Working Days / Week</label>
              <input type="number" min={1} max={7} {...register("max_working_days_per_week")} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1.5">Supported Process Skills</label>
            <div className="flex flex-wrap gap-2">
              {processes.map((proc) => {
                const checked = selectedSkills.includes(proc.id);
                return (
                  <button
                    key={proc.id}
                    type="button"
                    onClick={() =>
                      setSelectedSkills((prev) =>
                        checked ? prev.filter((id) => id !== proc.id) : [...prev, proc.id]
                      )
                    }
                    className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                      checked
                        ? "border-indigo-700 bg-indigo-50 text-indigo-900"
                        : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    {proc.code} · {proc.name}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saveMutation.isPending}>
              {editing ? "Save Changes" : "Create Employee"}
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(confirmToggle)}
        onClose={() => setConfirmToggle(null)}
        onConfirm={() => confirmToggle && toggleActiveMutation.mutate(confirmToggle)}
        title={confirmToggle?.is_active ? "Deactivate Employee" : "Reactivate Employee"}
        message={
          confirmToggle?.is_active
            ? `Are you sure you want to deactivate ${confirmToggle.full_name}? Employees with existing roster history are soft-deactivated to preserve historical records.`
            : `Reactivate ${confirmToggle?.full_name} so they can be scheduled in upcoming rosters?`
        }
        confirmLabel={confirmToggle?.is_active ? "Deactivate" : "Reactivate"}
        variant={confirmToggle?.is_active ? "danger" : "primary"}
        loading={toggleActiveMutation.isPending}
      />
    </div>
  );
}
