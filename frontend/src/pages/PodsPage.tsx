import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarDays, Pencil, Plus, Users } from "lucide-react";
import { coverageApi, employeesApi, podsApi } from "../api/endpoints";
import { extractErrorMessage } from "../api/client";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../contexts/ToastContext";
import { Badge, statusVariant } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Modal } from "../components/ui/Modal";
import { LoadingSpinner } from "../components/ui/StateViews";
import type { Pod } from "../types";

export function PodsPage() {
  const { isManager } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Pod | null>(null);
  const [form, setForm] = useState({ code: "", name: "", description: "", pod_lead_id: "", is_active: true });

  const { data: pods = [], isLoading } = useQuery({ queryKey: ["pods"], queryFn: podsApi.list });
  const { data: empData } = useQuery({ queryKey: ["employees-all"], queryFn: () => employeesApi.list({ page_size: 300 }) });
  const { data: coverage } = useQuery({ queryKey: ["coverage-summary"], queryFn: () => coverageApi.summary() });

  const employees = empData?.items || [];
  const podCovMap = new Map((coverage?.by_pod || []).map((p) => [p.id, p]));

  const saveMutation = useMutation({
    mutationFn: () => {
      const payload = {
        code: form.code,
        name: form.name,
        description: form.description || null,
        pod_lead_id: form.pod_lead_id ? Number(form.pod_lead_id) : null,
        is_active: form.is_active,
      };
      return editing ? podsApi.update(editing.id, payload) : podsApi.create(payload);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["pods"] });
      qc.invalidateQueries({ queryKey: ["employees"] });
      toast.success(editing ? "Pod updated" : "Pod created");
      setModalOpen(false);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const openCreate = () => {
    setEditing(null);
    setForm({ code: "", name: "", description: "", pod_lead_id: "", is_active: true });
    setModalOpen(true);
  };

  const openEdit = (pod: Pod) => {
    setEditing(pod);
    setForm({
      code: pod.code,
      name: pod.name,
      description: pod.description || "",
      pod_lead_id: pod.pod_lead_id ? String(pod.pod_lead_id) : "",
      is_active: pod.is_active,
    });
    setModalOpen(true);
  };

  if (isLoading) return <LoadingSpinner label="Loading operational pods..." />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Pods & Teams</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Operational teams led by dedicated pod leads (non-duplicated employee records)
          </p>
        </div>
        {isManager && (
          <Button icon={<Plus className="h-4 w-4" />} onClick={openCreate}>Create Pod</Button>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {pods.map((pod) => {
          const cov = podCovMap.get(pod.id);
          const members = employees.filter((e) => e.pod_id === pod.id);
          return (
            <Card key={pod.id} className="flex flex-col">
              <div className="p-5 flex-1 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs text-slate-500">{pod.code}</span>
                      <Badge variant={statusVariant(pod.is_active ? "ACTIVE" : "INACTIVE")}>
                        {pod.is_active ? "Active" : "Inactive"}
                      </Badge>
                    </div>
                    <h3 className="text-base font-semibold text-slate-900 mt-1">{pod.name}</h3>
                  </div>
                  {isManager && (
                    <Button variant="ghost" size="sm" onClick={() => openEdit(pod)} aria-label="Edit pod">
                      <Pencil className="h-3.5 w-3.5" />
                    </Button>
                  )}
                </div>
                <p className="text-xs text-slate-500">{pod.description || "Operational delivery pod."}</p>

                <div className="grid grid-cols-2 gap-2 text-xs bg-slate-50 rounded-lg p-3 border border-slate-100">
                  <div>
                    <span className="text-slate-500">Pod Lead</span>
                    <p className="font-medium text-slate-900">{pod.pod_lead_name || "Unassigned"}</p>
                  </div>
                  <div>
                    <span className="text-slate-500">Team Size</span>
                    <p className="font-medium text-slate-900">{pod.active_employee_count} active</p>
                  </div>
                  <div>
                    <span className="text-slate-500">Pod Coverage</span>
                    <p className="font-semibold text-slate-900">{cov ? `${cov.coverage_percentage.toFixed(1)}%` : "—"}</p>
                  </div>
                  <div>
                    <span className="text-slate-500">Gap Slots</span>
                    <p className={`font-semibold ${cov && cov.gap_slots > 0 ? "text-rose-700" : "text-emerald-700"}`}>
                      {cov ? cov.gap_slots : 0}
                    </p>
                  </div>
                </div>

                <div>
                  <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400 mb-1.5">Members</p>
                  <div className="flex flex-wrap gap-1.5">
                    {members.slice(0, 8).map((m) => (
                      <Badge key={m.id} variant={m.id === pod.pod_lead_id ? "navy" : "neutral"}>
                        {m.full_name}
                      </Badge>
                    ))}
                    {members.length > 8 && <Badge>+{members.length - 8} more</Badge>}
                  </div>
                </div>
              </div>
              <div className="border-t border-slate-100 px-5 py-3 flex items-center justify-between">
                <Button variant="ghost" size="sm" icon={<Users className="h-3.5 w-3.5" />} onClick={() => navigate("/employees")}>
                  View Team
                </Button>
                <Button variant="secondary" size="sm" icon={<CalendarDays className="h-3.5 w-3.5" />} onClick={() => navigate(`/roster?view=pod&podId=${pod.id}`)}>
                  Pod Roster
                </Button>
              </div>
            </Card>
          );
        })}
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? `Edit ${editing.name}` : "Create Operational Pod"} size="md">
        <div className="space-y-3.5">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Pod Code *</label>
            <input
              value={form.code}
              disabled={Boolean(editing)}
              onChange={(e) => setForm({ ...form, code: e.target.value })}
              placeholder="POD-06"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm disabled:bg-slate-100"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Pod Name *</label>
            <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Description</label>
            <textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} rows={2} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Pod Lead (Active Employee)</label>
            <select value={form.pod_lead_id} onChange={(e) => setForm({ ...form, pod_lead_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
              <option value="">Select pod lead...</option>
              {employees.filter((e) => e.is_active).map((e) => (
                <option key={e.id} value={e.id}>{e.full_name} ({e.employee_code})</option>
              ))}
            </select>
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
            Pod is active
          </label>
          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button onClick={() => saveMutation.mutate()} loading={saveMutation.isPending}>Save Pod</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
