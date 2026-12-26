import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { assignmentsApi, brandsApi, employeesApi, processesApi } from "../api/endpoints";
import { extractErrorMessage } from "../api/client";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../contexts/ToastContext";
import { Badge, statusVariant } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { Modal } from "../components/ui/Modal";
import { LoadingSpinner } from "../components/ui/StateViews";
import type { Assignment, AssignmentStatus, ResponsibilityType, ShiftType } from "../types";
import { formatDate } from "../utils/formatters";

export function AssignmentsPage() {
  const { isManager } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();

  const [brandFilter, setBrandFilter] = useState("");
  const [processFilter, setProcessFilter] = useState("");
  const [employeeFilter, setEmployeeFilter] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Assignment | null>(null);
  const [deleting, setDeleting] = useState<Assignment | null>(null);
  const [form, setForm] = useState({
    employee_id: "",
    brand_id: "",
    process_id: "",
    shift: "GENERAL" as ShiftType,
    responsibility_type: "PRIMARY" as ResponsibilityType,
    status: "ACTIVE" as AssignmentStatus,
    effective_start_date: new Date().toISOString().split("T")[0],
    effective_end_date: "",
  });

  const { data: brands = [] } = useQuery({ queryKey: ["brands"], queryFn: brandsApi.list });
  const { data: processes = [] } = useQuery({ queryKey: ["processes"], queryFn: processesApi.list });
  const { data: empData } = useQuery({ queryKey: ["employees-all"], queryFn: () => employeesApi.list({ page_size: 300 }) });
  const employees = empData?.items || [];

  const { data: assignments = [], isLoading } = useQuery({
    queryKey: ["assignments", brandFilter, processFilter, employeeFilter],
    queryFn: () =>
      assignmentsApi.list({
        brand_id: brandFilter ? Number(brandFilter) : undefined,
        process_id: processFilter ? Number(processFilter) : undefined,
        employee_id: employeeFilter ? Number(employeeFilter) : undefined,
      }),
  });

  const saveMutation = useMutation({
    mutationFn: () => {
      if (editing) {
        return assignmentsApi.update(editing.id, {
          shift: form.shift,
          responsibility_type: form.responsibility_type,
          status: form.status,
          effective_start_date: form.effective_start_date,
          effective_end_date: form.effective_end_date || null,
        });
      }
      return assignmentsApi.create({
        employee_id: Number(form.employee_id),
        brand_id: Number(form.brand_id),
        process_id: Number(form.process_id),
        shift: form.shift,
        responsibility_type: form.responsibility_type,
        effective_start_date: form.effective_start_date,
        effective_end_date: form.effective_end_date || null,
        status: form.status,
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["assignments"] });
      qc.invalidateQueries({ queryKey: ["brands"] });
      qc.invalidateQueries({ queryKey: ["employees"] });
      qc.invalidateQueries({ queryKey: ["dashboard-analytics"] });
      toast.success(editing ? "Assignment updated" : "Resource assignment added (operating rule ensured)");
      setModalOpen(false);
      setEditing(null);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => assignmentsApi.remove(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["assignments"] });
      qc.invalidateQueries({ queryKey: ["brands"] });
      qc.invalidateQueries({ queryKey: ["employees"] });
      toast.success("Assignment removed");
      setDeleting(null);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const openCreate = () => {
    setEditing(null);
    setForm({
      employee_id: employees[0] ? String(employees[0].id) : "",
      brand_id: brands[0] ? String(brands[0].id) : "",
      process_id: processes[0] ? String(processes[0].id) : "",
      shift: "GENERAL",
      responsibility_type: "BACKUP",
      status: "ACTIVE",
      effective_start_date: new Date().toISOString().split("T")[0],
      effective_end_date: "",
    });
    setModalOpen(true);
  };

  const openEdit = (a: Assignment) => {
    setEditing(a);
    setForm({
      employee_id: String(a.employee_id),
      brand_id: String(a.brand_id),
      process_id: String(a.process_id),
      shift: a.shift,
      responsibility_type: a.responsibility_type,
      status: a.status,
      effective_start_date: a.effective_start_date,
      effective_end_date: a.effective_end_date || "",
    });
    setModalOpen(true);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Resource Allocations & Assignments</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Many-to-many mapping across Employees, Brands, and Processes (Primary & Backup)
          </p>
        </div>
        {isManager && (
          <Button icon={<Plus className="h-4 w-4" />} onClick={openCreate}>
            New Assignment
          </Button>
        )}
      </div>

      <Card className="p-3.5">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <select value={brandFilter} onChange={(e) => setBrandFilter(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
            <option value="">All Brands</option>
            {brands.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </select>
          <select value={processFilter} onChange={(e) => setProcessFilter(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
            <option value="">All Processes</option>
            {processes.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.code})</option>)}
          </select>
          <select value={employeeFilter} onChange={(e) => setEmployeeFilter(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
            <option value="">All Employees</option>
            {employees.map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.employee_code})</option>)}
          </select>
        </div>
      </Card>

      <Card className="overflow-hidden">
        {isLoading ? (
          <LoadingSpinner label="Loading assignments..." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Employee</th>
                  <th className="px-4 py-3">Brand</th>
                  <th className="px-4 py-3">Process</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Shift</th>
                  <th className="px-4 py-3">Effective Period</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {assignments.map((a) => (
                  <tr key={a.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <p className="font-medium text-slate-900">{a.employee_name}</p>
                      <p className="text-xs text-slate-500">{a.employee_code} · {a.pod_name || "—"}</p>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium text-slate-800">{a.brand_name}</p>
                      <p className="text-xs text-slate-500">{a.brand_code}</p>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant="info">{a.process_code}</Badge>
                      <span className="ml-1.5 text-xs text-slate-600">{a.process_name}</span>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={a.responsibility_type === "PRIMARY" ? "navy" : "purple"}>
                        {a.responsibility_type}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-xs font-medium text-slate-700">{a.shift}</td>
                    <td className="px-4 py-3 text-xs text-slate-600 whitespace-nowrap">
                      {formatDate(a.effective_start_date)} → {a.effective_end_date ? formatDate(a.effective_end_date) : "Ongoing"}
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={statusVariant(a.status)}>{a.status}</Badge>
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      {isManager && (
                        <div className="inline-flex items-center gap-1">
                          <Button variant="ghost" size="sm" aria-label={`Edit assignment ${a.id}`} onClick={() => openEdit(a)}>
                            <Pencil className="h-3.5 w-3.5" />
                          </Button>
                          <Button variant="ghost" size="sm" aria-label={`Remove assignment ${a.id}`} onClick={() => setDeleting(a)}>
                            <Trash2 className="h-3.5 w-3.5 text-rose-600" />
                          </Button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Edit Assignment: ${editing.employee_name}` : "Create Assignment"}
        subtitle={
          editing
            ? `${editing.brand_name} / ${editing.process_name} (${editing.process_code})`
            : "Assign an employee as Primary or Backup for a brand and process"
        }
        size="md"
      >
        <div className="space-y-3.5">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Employee *</label>
            <select
              disabled={Boolean(editing)}
              value={form.employee_id}
              onChange={(e) => setForm({ ...form, employee_id: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white disabled:bg-slate-100"
            >
              {employees.filter((e) => e.is_active || String(e.id) === form.employee_id).map((e) => (
                <option key={e.id} value={e.id}>{e.full_name} ({e.employee_code} · {e.pod_name || "No pod"})</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Brand *</label>
            <select
              disabled={Boolean(editing)}
              value={form.brand_id}
              onChange={(e) => setForm({ ...form, brand_id: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white disabled:bg-slate-100"
            >
              {brands.filter((b) => b.is_active || String(b.id) === form.brand_id).map((b) => (
                <option key={b.id} value={b.id}>{b.name} ({b.staffing_model})</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Process *</label>
            <select
              disabled={Boolean(editing)}
              value={form.process_id}
              onChange={(e) => setForm({ ...form, process_id: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white disabled:bg-slate-100"
            >
              {processes.filter((p) => p.is_active || String(p.id) === form.process_id).map((p) => (
                <option key={p.id} value={p.id}>{p.name} ({p.code})</option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Responsibility</label>
              <select value={form.responsibility_type} onChange={(e) => setForm({ ...form, responsibility_type: e.target.value as ResponsibilityType })} className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm bg-white">
                <option value="PRIMARY">PRIMARY</option>
                <option value="BACKUP">BACKUP</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Shift</label>
              <select value={form.shift} onChange={(e) => setForm({ ...form, shift: e.target.value as ShiftType })} className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm bg-white">
                <option value="MORNING">MORNING</option>
                <option value="GENERAL">GENERAL</option>
                <option value="EVENING">EVENING</option>
                <option value="NIGHT">NIGHT</option>
                <option value="FLEX">FLEX</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Status</label>
              <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value as AssignmentStatus })} className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm bg-white">
                <option value="ACTIVE">ACTIVE</option>
                <option value="INACTIVE">INACTIVE</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Effective Start *</label>
              <input type="date" value={form.effective_start_date} onChange={(e) => setForm({ ...form, effective_start_date: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Effective End (optional)</label>
              <input type="date" value={form.effective_end_date} onChange={(e) => setForm({ ...form, effective_end_date: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button onClick={() => saveMutation.mutate()} loading={saveMutation.isPending}>
              {editing ? "Save Changes" : "Add Assignment"}
            </Button>
          </div>
        </div>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        onConfirm={() => deleting && deleteMutation.mutate(deleting.id)}
        title="Remove Assignment"
        message={`Remove ${deleting?.employee_name} from ${deleting?.brand_name} / ${deleting?.process_name}? Existing draft rosters may show coverage gaps upon revalidation.`}
        confirmLabel="Remove"
        loading={deleteMutation.isPending}
      />
    </div>
  );
}
