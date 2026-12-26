import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { brandsApi, holidaysApi } from "../api/endpoints";
import { extractErrorMessage } from "../api/client";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../contexts/ToastContext";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Modal } from "../components/ui/Modal";
import { LoadingSpinner } from "../components/ui/StateViews";
import type { HolidayType } from "../types";
import { formatDate } from "../utils/formatters";

export function HolidaysPage() {
  const { isManager } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();

  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    name: "",
    date: new Date().toISOString().split("T")[0],
    holiday_type: "NATIONAL" as HolidayType,
    is_global: true,
    brand_ids: [] as number[],
    description: "",
  });

  const { data: holidays = [], isLoading } = useQuery({ queryKey: ["holidays"], queryFn: () => holidaysApi.list() });
  const { data: brands = [] } = useQuery({ queryKey: ["brands"], queryFn: brandsApi.list });

  const createMutation = useMutation({
    mutationFn: () => holidaysApi.create(form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["holidays"] });
      toast.success("Holiday created & draft rosters revalidated");
      setModalOpen(false);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => holidaysApi.remove(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["holidays"] });
      toast.success("Holiday removed");
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  if (isLoading) return <LoadingSpinner label="Loading public holidays..." />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Public & Brand Holidays</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Supports global and brand-specific holidays. 365-day processes continue operating automatically on holidays.
          </p>
        </div>
        {isManager && (
          <Button
            icon={<Plus className="h-4 w-4" />}
            onClick={() => {
              setForm({ name: "", date: new Date().toISOString().split("T")[0], holiday_type: "NATIONAL", is_global: true, brand_ids: [], description: "" });
              setModalOpen(true);
            }}
          >
            Add Holiday
          </Button>
        )}
      </div>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
              <tr>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Holiday Name</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Applicability</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {holidays.map((h) => (
                <tr key={h.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-medium text-slate-900 whitespace-nowrap">{formatDate(h.date)}</td>
                  <td className="px-4 py-3">
                    <p className="font-medium text-slate-900">{h.name}</p>
                    <p className="text-xs text-slate-500">{h.description || "—"}</p>
                  </td>
                  <td className="px-4 py-3"><Badge variant="teal">{h.holiday_type}</Badge></td>
                  <td className="px-4 py-3">
                    {h.is_global ? (
                      <Badge variant="navy">Global (All Non-365d Processes)</Badge>
                    ) : (
                      <div className="flex flex-wrap gap-1">
                        {h.brand_names.map((bn) => <Badge key={bn} variant="purple">{bn}</Badge>)}
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {isManager && (
                      <Button variant="ghost" size="sm" aria-label={`Delete holiday ${h.name}`} onClick={() => deleteMutation.mutate(h.id)}>
                        <Trash2 className="h-3.5 w-3.5 text-rose-600" />
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Add Public / Brand Holiday" size="md">
        <div className="space-y-3.5">
          <div><label className="block text-xs font-medium text-slate-700 mb-1">Holiday Name *</label><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="block text-xs font-medium text-slate-700 mb-1">Date *</label><input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" /></div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Type</label>
              <select value={form.holiday_type} onChange={(e) => setForm({ ...form, holiday_type: e.target.value as HolidayType })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
                <option value="NATIONAL">National</option>
                <option value="REGIONAL">Regional</option>
                <option value="COMPANY">Company</option>
                <option value="OPTIONAL">Optional</option>
                <option value="BRAND_SPECIFIC">Brand Specific</option>
              </select>
            </div>
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input type="checkbox" checked={form.is_global} onChange={(e) => setForm({ ...form, is_global: e.target.checked })} />
            Applies globally to all brands (processes with 365-day rule still operate)
          </label>
          {!form.is_global && (
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1.5">Select Applicable Brands</label>
              <div className="flex flex-wrap gap-1.5 max-h-40 overflow-y-auto">
                {brands.map((b) => {
                  const selected = form.brand_ids.includes(b.id);
                  return (
                    <button
                      key={b.id}
                      type="button"
                      onClick={() =>
                        setForm((f) => ({
                          ...f,
                          brand_ids: selected ? f.brand_ids.filter((id) => id !== b.id) : [...f.brand_ids, b.id],
                        }))
                      }
                      className={`rounded-md border px-2 py-1 text-xs ${selected ? "border-indigo-700 bg-indigo-50 text-indigo-900" : "border-slate-200 text-slate-600"}`}
                    >
                      {b.code}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
          <div><label className="block text-xs font-medium text-slate-700 mb-1">Description</label><textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" /></div>
          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button onClick={() => createMutation.mutate()} loading={createMutation.isPending}>Save Holiday</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
