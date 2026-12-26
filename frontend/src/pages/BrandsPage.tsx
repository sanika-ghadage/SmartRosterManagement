import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarDays, Pencil, Plus } from "lucide-react";
import { brandsApi, coverageApi } from "../api/endpoints";
import { extractErrorMessage } from "../api/client";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../contexts/ToastContext";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Modal } from "../components/ui/Modal";
import { LoadingSpinner } from "../components/ui/StateViews";
import type { Brand } from "../types";

export function BrandsPage() {
  const { isManager } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Brand | null>(null);
  const [form, setForm] = useState({ code: "", name: "", industry: "D2C Retail", description: "", is_active: true });

  const { data: brands = [], isLoading } = useQuery({ queryKey: ["brands"], queryFn: brandsApi.list });
  const { data: coverage } = useQuery({ queryKey: ["coverage-summary"], queryFn: () => coverageApi.summary() });
  const covMap = new Map((coverage?.by_brand || []).map((b) => [b.id, b]));

  const saveMutation = useMutation({
    mutationFn: () => (editing ? brandsApi.update(editing.id, form) : brandsApi.create(form)),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["brands"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      toast.success(editing ? "Brand updated" : "Brand created");
      setModalOpen(false);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  if (isLoading) return <LoadingSpinner label="Loading D2C brands..." />;

  const singleCount = brands.filter((b) => b.staffing_model === "SINGLE_RESOURCE").length;
  const multiCount = brands.filter((b) => b.staffing_model === "MULTI_RESOURCE").length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Brands</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            {brands.length} D2C brands · {singleCount} Single-Resource ({brands.length ? Math.round((singleCount / brands.length) * 100) : 0}%) · {multiCount} Multi-Resource
          </p>
        </div>
        {isManager && (
          <Button
            icon={<Plus className="h-4 w-4" />}
            onClick={() => {
              setEditing(null);
              setForm({ code: "", name: "", industry: "D2C Retail", description: "", is_active: true });
              setModalOpen(true);
            }}
          >
            Add Brand
          </Button>
        )}
      </div>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
              <tr>
                <th className="px-4 py-3">Brand</th>
                <th className="px-4 py-3">Staffing Model</th>
                <th className="px-4 py-3">Processes</th>
                <th className="px-4 py-3">Assigned Team</th>
                <th className="px-4 py-3">Coverage</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {brands.map((brand) => {
                const cov = covMap.get(brand.id);
                return (
                  <tr key={brand.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <p className="font-medium text-slate-900">{brand.name}</p>
                      <p className="text-xs text-slate-500">{brand.code} · {brand.industry}</p>
                    </td>
                    <td className="px-4 py-3">
                      <Badge
                        variant={
                          brand.staffing_model === "MULTI_RESOURCE"
                            ? "purple"
                            : brand.staffing_model === "SINGLE_RESOURCE"
                              ? "navy"
                              : "warning"
                        }
                      >
                        {brand.staffing_model.replace("_", " ")}
                      </Badge>
                      <p className="text-[11px] text-slate-500 mt-0.5">{brand.primary_employee_count} primary · {brand.assigned_employee_count} total</p>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {brand.process_codes.map((c) => <Badge key={c} variant="info">{c}</Badge>)}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700 max-w-xs">
                      {brand.employee_names.length > 0 ? brand.employee_names.join(", ") : "—"}
                    </td>
                    <td className="px-4 py-3">
                      {cov ? (
                        <div>
                          <Badge variant={cov.coverage_percentage >= 100 ? "success" : cov.coverage_percentage >= 90 ? "warning" : "danger"}>
                            {cov.coverage_percentage.toFixed(1)}%
                          </Badge>
                          {cov.gap_slots > 0 && <p className="text-[11px] text-rose-600 mt-0.5">{cov.gap_slots} gap slot(s)</p>}
                        </div>
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <div className="inline-flex gap-1">
                        <Button variant="ghost" size="sm" onClick={() => navigate(`/roster?view=brand&brandId=${brand.id}`)} title="View brand roster">
                          <CalendarDays className="h-3.5 w-3.5" />
                        </Button>
                        {isManager && (
                          <Button
                            variant="ghost"
                            size="sm"
                            aria-label={`Edit brand ${brand.name}`}
                            onClick={() => {
                              setEditing(brand);
                              setForm({
                                code: brand.code,
                                name: brand.name,
                                industry: brand.industry,
                                description: brand.description || "",
                                is_active: brand.is_active,
                              });
                              setModalOpen(true);
                            }}
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? `Edit ${editing.name}` : "Add D2C Brand"} size="md">
        <div className="space-y-3.5">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Brand Code *</label>
            <input value={form.code} disabled={Boolean(editing)} onChange={(e) => setForm({ ...form, code: e.target.value })} placeholder="BRD-13" className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm disabled:bg-slate-100" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Brand Name *</label>
            <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Industry / Category</label>
            <input value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Description</label>
            <textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} rows={3} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
            Brand is active
          </label>
          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button onClick={() => saveMutation.mutate()} loading={saveMutation.isPending}>Save Brand</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
