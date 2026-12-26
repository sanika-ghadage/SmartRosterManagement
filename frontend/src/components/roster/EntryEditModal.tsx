import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Trash2 } from "lucide-react";
import { rostersApi } from "../../api/endpoints";
import { extractErrorMessage } from "../../api/client";
import { useToast } from "../../contexts/ToastContext";
import { Badge, severityVariant } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Modal } from "../ui/Modal";
import type {
  Brand,
  Employee,
  ManualEditImpact,
  Process,
  RosterEntry,
  RosterEntryStatus,
} from "../../types";
import { formatDate } from "../../utils/formatters";

interface EntryEditModalProps {
  open: boolean;
  onClose: () => void;
  rosterId: number;
  entry: RosterEntry | null;
  defaultDate?: string;
  defaultEmployeeId?: number;
  employees: Employee[];
  brands: Brand[];
  processes: Process[];
}

export function EntryEditModal({
  open,
  onClose,
  rosterId,
  entry,
  defaultDate,
  defaultEmployeeId,
  employees,
  brands,
  processes,
}: EntryEditModalProps) {
  const toast = useToast();
  const qc = useQueryClient();

  const [date, setDate] = useState(defaultDate || "");
  const [employeeId, setEmployeeId] = useState(String(defaultEmployeeId || ""));
  const [entryStatus, setEntryStatus] = useState<RosterEntryStatus>("WORKING");
  const [brandId, setBrandId] = useState("");
  const [processId, setProcessId] = useState("");
  const [shift, setShift] = useState("GENERAL");
  const [notes, setNotes] = useState("");
  const [preview, setPreview] = useState<ManualEditImpact | null>(null);

  useEffect(() => {
    if (!open) return;
    setPreview(null);
    if (entry) {
      setDate(entry.date);
      setEmployeeId(String(entry.employee_id));
      setEntryStatus(entry.entry_status);
      setBrandId(entry.brand_id ? String(entry.brand_id) : brands[0] ? String(brands[0].id) : "");
      setProcessId(entry.process_id ? String(entry.process_id) : processes[0] ? String(processes[0].id) : "");
      setShift(entry.shift === "OFF" ? "GENERAL" : entry.shift);
      setNotes(entry.notes || "");
    } else {
      setDate(defaultDate || "");
      setEmployeeId(String(defaultEmployeeId || employees[0]?.id || ""));
      setEntryStatus("WORKING");
      setBrandId(brands[0] ? String(brands[0].id) : "");
      setProcessId(processes[0] ? String(processes[0].id) : "");
      setShift("GENERAL");
      setNotes("");
    }
  }, [open, entry, defaultDate, defaultEmployeeId, brands, processes, employees]);

  const buildPayload = (dryRun: boolean) => ({
    date: entry ? undefined : date,
    employee_id: Number(employeeId),
    entry_status: entryStatus,
    brand_id: entryStatus === "WORKING" && brandId ? Number(brandId) : null,
    process_id: entryStatus === "WORKING" && processId ? Number(processId) : null,
    shift: entryStatus === "WORKING" ? shift : "OFF",
    notes: notes || null,
    dry_run: dryRun,
  });

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ["roster"] });
    qc.invalidateQueries({ queryKey: ["rosters"] });
    qc.invalidateQueries({ queryKey: ["conflicts"] });
    qc.invalidateQueries({ queryKey: ["coverage-summary"] });
    qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    qc.invalidateQueries({ queryKey: ["dashboard-analytics"] });
  };

  const previewMutation = useMutation({
    mutationFn: () =>
      entry
        ? rostersApi.editEntry(rosterId, entry.id, buildPayload(true))
        : rostersApi.addEntry(rosterId, buildPayload(true)),
    onSuccess: (res) => setPreview(res),
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const saveMutation = useMutation({
    mutationFn: () =>
      entry
        ? rostersApi.editEntry(rosterId, entry.id, buildPayload(false))
        : rostersApi.addEntry(rosterId, buildPayload(false)),
    onSuccess: (res) => {
      invalidate();
      if (res.mandatory_conflicts_after > res.mandatory_conflicts_before) {
        toast.info(`Saved as ${res.roster_status}. Note: ${res.newly_created_conflicts.length} new conflict(s) detected.`);
      } else {
        toast.success(`Roster entry saved (${res.coverage_after.toFixed(1)}% coverage).`);
      }
      onClose();
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: () => rostersApi.deleteEntry(rosterId, entry!.id),
    onSuccess: () => {
      invalidate();
      toast.success("Entry removed and roster revalidated.");
      onClose();
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={entry ? `Edit Roster Entry · ${formatDate(entry.date)}` : "Add Manual Roster Entry"}
      subtitle="Preview validation impact before saving — invalid edits automatically flag conflicts and prevent silent publication"
    >
      <div className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Date</label>
            <input
              type="date"
              value={date}
              disabled={Boolean(entry)}
              onChange={(e) => {
                setDate(e.target.value);
                setPreview(null);
              }}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm disabled:bg-slate-100"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Employee</label>
            <select
              value={employeeId}
              onChange={(e) => {
                setEmployeeId(e.target.value);
                setPreview(null);
              }}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
            >
              {employees.filter((e) => e.is_active).map((e) => (
                <option key={e.id} value={e.id}>
                  {e.full_name} ({e.employee_code})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Entry Status</label>
            <select
              value={entryStatus}
              onChange={(e) => {
                setEntryStatus(e.target.value as RosterEntryStatus);
                setPreview(null);
              }}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
            >
              <option value="WORKING">Working</option>
              <option value="WEEKLY_OFF">Weekly Off</option>
              <option value="LEAVE">Leave</option>
              <option value="HOLIDAY">Public Holiday</option>
              <option value="COMP_OFF">Comp-Off</option>
              <option value="UNAVAILABLE">Unavailable</option>
            </select>
          </div>
          {entryStatus === "WORKING" && (
            <>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Shift</label>
                <select
                  value={shift}
                  onChange={(e) => {
                    setShift(e.target.value);
                    setPreview(null);
                  }}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
                >
                  <option value="MORNING">MORNING (06:00–14:00)</option>
                  <option value="GENERAL">GENERAL (09:00–18:00)</option>
                  <option value="EVENING">EVENING (14:00–22:00)</option>
                  <option value="NIGHT">NIGHT (22:00–06:00)</option>
                  <option value="FLEX">FLEX</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Brand</label>
                <select
                  value={brandId}
                  onChange={(e) => {
                    setBrandId(e.target.value);
                    setPreview(null);
                  }}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
                >
                  {brands.filter((b) => b.is_active).map((b) => (
                    <option key={b.id} value={b.id}>{b.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Process</label>
                <select
                  value={processId}
                  onChange={(e) => {
                    setProcessId(e.target.value);
                    setPreview(null);
                  }}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
                >
                  {processes.filter((p) => p.is_active).map((p) => (
                    <option key={p.id} value={p.id}>{p.name} ({p.code})</option>
                  ))}
                </select>
              </div>
            </>
          )}
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Notes</label>
          <input
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Reason for manual adjustment..."
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>

        {/* Live Validation Preview Panel */}
        {preview && (
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-900">Validation Impact Preview</span>
              <Badge variant={preview.newly_created_conflicts.length > 0 ? "danger" : "success"}>
                {preview.newly_created_conflicts.length > 0 ? "Creates Conflicts" : "Safe Change"}
              </Badge>
            </div>
            <div className="grid grid-cols-3 gap-2 text-xs">
              <div className="bg-white rounded-md border p-2">
                <p className="text-slate-500">Coverage</p>
                <p className="font-semibold text-slate-900">
                  {preview.coverage_before.toFixed(1)}% → {preview.coverage_after.toFixed(1)}%
                </p>
              </div>
              <div className="bg-white rounded-md border p-2">
                <p className="text-slate-500">Mandatory Conflicts</p>
                <p className="font-semibold text-slate-900">
                  {preview.mandatory_conflicts_before} → {preview.mandatory_conflicts_after}
                </p>
              </div>
              <div className="bg-white rounded-md border p-2">
                <p className="text-slate-500">Resolved</p>
                <p className="font-semibold text-emerald-700">{preview.resolved_conflicts_count}</p>
              </div>
            </div>
            {preview.newly_created_conflicts.length > 0 ? (
              <div className="space-y-1.5">
                <p className="text-[11px] font-medium text-rose-700 flex items-center gap-1">
                  <AlertTriangle className="h-3.5 w-3.5" /> Newly Created Conflicts:
                </p>
                {preview.newly_created_conflicts.map((c, idx) => (
                  <div key={idx} className="text-xs bg-rose-50 border border-rose-200 rounded px-2.5 py-1.5 text-rose-900">
                    <Badge variant={severityVariant(c.severity)} className="mr-1.5">{c.severity}</Badge>
                    {c.description}
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-emerald-700 flex items-center gap-1">
                <CheckCircle2 className="h-3.5 w-3.5" /> No new conflicts introduced by this edit.
              </p>
            )}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-slate-100">
          <div>
            {entry && (
              <Button
                variant="ghost"
                size="sm"
                icon={<Trash2 className="h-3.5 w-3.5 text-rose-600" />}
                onClick={() => deleteMutation.mutate()}
                loading={deleteMutation.isPending}
              >
                <span className="text-rose-700">Remove Entry</span>
              </Button>
            )}
          </div>
          <div className="flex gap-2">
            <Button variant="secondary" onClick={onClose}>Cancel</Button>
            <Button variant="secondary" onClick={() => previewMutation.mutate()} loading={previewMutation.isPending}>
              Preview Impact
            </Button>
            <Button onClick={() => saveMutation.mutate()} loading={saveMutation.isPending}>
              {preview && preview.newly_created_conflicts.length > 0 ? "Save Anyway (Draft)" : "Confirm & Save"}
            </Button>
          </div>
        </div>
      </div>
    </Modal>
  );
}
