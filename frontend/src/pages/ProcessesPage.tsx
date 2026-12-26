import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus } from "lucide-react";
import { processesApi } from "../api/endpoints";
import { extractErrorMessage } from "../api/client";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../contexts/ToastContext";
import { Badge, statusVariant } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Modal } from "../components/ui/Modal";
import { LoadingSpinner } from "../components/ui/StateViews";
import type { CalendarType, Process, ShiftType } from "../types";
import { CALENDAR_TYPE_LABELS } from "../utils/formatters";

export function ProcessesPage() {
  const { isManager } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Process | null>(null);
  const [form, setForm] = useState({
    code: "",
    name: "",
    description: "",
    default_calendar_type: "MON_SAT_NO_HOLIDAYS" as CalendarType,
    default_min_staffing: 1,
    default_shift: "GENERAL" as ShiftType,
    required_skills_text: "",
    is_active: true,
  });

  const { data: processes = [], isLoading } = useQuery({ queryKey: ["processes"], queryFn: processesApi.list });

  const saveMutation = useMutation({
    mutationFn: () => {
      const payload = {
        code: form.code,
        name: form.name,
        description: form.description || null,
        default_calendar_type: form.default_calendar_type,
        default_min_staffing: Number(form.default_min_staffing),
        default_shift: form.default_shift,
        required_skills: form.required_skills_text.split(",").map((s) => s.trim()).filter(Boolean),
        is_active: form.is_active,
      };
      return editing ? processesApi.update(editing.id, payload) : processesApi.create(payload);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["processes"] });
      toast.success(editing ? "Process updated" : "Process created");
      setModalOpen(false);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  if (isLoading) return <LoadingSpinner label="Loading operational processes..." />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Operational Processes</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Add or modify D2C workflow queues dynamically without changing source code
          </p>
        </div>
        {isManager && (
          <Button
            icon={<Plus className="h-4 w-4" />}
            onClick={() => {
              setEditing(null);
              setForm({
                code: "",
                name: "",
                description: "",
                default_calendar_type: "MON_SAT_NO_HOLIDAYS",
                default_min_staffing: 1,
                default_shift: "GENERAL",
                required_skills_text: "",
                is_active: true,
              });
              setModalOpen(true);
            }}
          >
            Add Process
          </Button>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {processes.map((proc) => (
          <Card key={proc.id} className="p-5 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <Badge variant="navy">{proc.code}</Badge>
                  <Badge variant={statusVariant(proc.is_active ? "ACTIVE" : "INACTIVE")}>
                    {proc.is_active ? "Active" : "Inactive"}
                  </Badge>
                </div>
                <h3 className="text-base font-semibold text-slate-900 mt-1.5">{proc.name}</h3>
              </div>
              {isManager && (
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Edit process ${proc.name}`}
                  onClick={() => {
                    setEditing(proc);
                    setForm({
                      code: proc.code,
                      name: proc.name,
                      description: proc.description || "",
                      default_calendar_type: proc.default_calendar_type,
                      default_min_staffing: proc.default_min_staffing,
                      default_shift: proc.default_shift,
                      required_skills_text: (proc.required_skills || []).join(", "),
                      is_active: proc.is_active,
                    });
                    setModalOpen(true);
                  }}
                >
                  <Pencil className="h-3.5 w-3.5" />
                </Button>
              )}
            </div>
            <p className="text-xs text-slate-500">{proc.description || "No description provided."}</p>
            <dl className="grid grid-cols-2 gap-2 text-xs bg-slate-50 rounded-lg p-3 border border-slate-100">
              <div><dt className="text-slate-500">Default Calendar</dt><dd className="font-medium text-slate-900">{CALENDAR_TYPE_LABELS[proc.default_calendar_type]}</dd></div>
              <div><dt className="text-slate-500">Default Shift</dt><dd className="font-medium text-slate-900">{proc.default_shift}</dd></div>
              <div><dt className="text-slate-500">Default Min Staffing</dt><dd className="font-medium text-slate-900">{proc.default_min_staffing} employee(s)</dd></div>
              <div><dt className="text-slate-500">Usage</dt><dd className="font-medium text-slate-900">{proc.brand_count} brand(s) · {proc.assigned_employee_count} staff</dd></div>
            </dl>
            {proc.required_skills?.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {proc.required_skills.map((skill) => <Badge key={skill}>{skill}</Badge>)}
              </div>
            )}
          </Card>
        ))}
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? `Edit ${editing.name}` : "Add Process"} size="md">
        <div className="space-y-3.5">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Process Code *</label>
              <input value={form.code} disabled={Boolean(editing)} onChange={(e) => setForm({ ...form, code: e.target.value })} placeholder="ESC" className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm disabled:bg-slate-100" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Default Min Staffing</label>
              <input type="number" min={1} max={50} value={form.default_min_staffing} onChange={(e) => setForm({ ...form, default_min_staffing: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Process Name *</label>
            <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Order Escalations" className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Default Calendar</label>
              <select value={form.default_calendar_type} onChange={(e) => setForm({ ...form, default_calendar_type: e.target.value as CalendarType })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
                {Object.entries(CALENDAR_TYPE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Default Shift</label>
              <select value={form.default_shift} onChange={(e) => setForm({ ...form, default_shift: e.target.value as ShiftType })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
                <option value="MORNING">MORNING</option>
                <option value="GENERAL">GENERAL</option>
                <option value="EVENING">EVENING</option>
                <option value="NIGHT">NIGHT</option>
                <option value="FLEX">FLEX</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Required Skills (comma-separated)</label>
            <input value={form.required_skills_text} onChange={(e) => setForm({ ...form, required_skills_text: e.target.value })} placeholder="Escalations, SLA Management" className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Description</label>
            <textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} rows={2} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
          </div>
          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button onClick={() => saveMutation.mutate()} loading={saveMutation.isPending}>Save Process</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
