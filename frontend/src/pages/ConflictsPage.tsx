import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  RefreshCw,
  ShieldAlert,
  UserPlus,
  Zap,
} from "lucide-react";
import {
  availabilityApi,
  conflictsApi,
  coverageApi,
  employeesApi,
  rostersApi,
} from "../api/endpoints";
import { extractErrorMessage } from "../api/client";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../contexts/ToastContext";
import { Badge, severityVariant, statusVariant } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { Modal } from "../components/ui/Modal";
import { LoadingSpinner } from "../components/ui/StateViews";
import type {
  BackupRecommendation,
  RegenerateAffectedResponse,
  SchedulingConflict,
} from "../types";
import { formatDate } from "../utils/formatters";

export function ConflictsPage() {
  const { isManager } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();

  const [selectedRosterId, setSelectedRosterId] = useState<number | null>(null);
  const [mandatoryFilter, setMandatoryFilter] = useState<string>("all");
  const [statusFilter, setStatusFilter] = useState<string>("OPEN");

  const [activeConflict, setActiveConflict] = useState<SchedulingConflict | null>(null);
  const [backups, setBackups] = useState<BackupRecommendation[]>([]);
  const [backupsLoading, setBackupsLoading] = useState(false);

  // Affected-date partial regeneration simulator (demonstrates Scenarios 2, 3, 4, 5)
  const [regenEmpId, setRegenEmpId] = useState("");
  const [regenDate, setRegenDate] = useState(() => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-15`;
  });
  const [markUnavailFirst, setMarkUnavailFirst] = useState(true);
  const [regenResult, setRegenResult] = useState<RegenerateAffectedResponse | null>(null);

  const { data: rosters = [] } = useQuery({ queryKey: ["rosters"], queryFn: () => rostersApi.list() });
  const activeRosterId = selectedRosterId ?? rosters[0]?.id ?? null;

  const { data: coverage } = useQuery({
    queryKey: ["coverage-summary", activeRosterId],
    queryFn: () => coverageApi.summary(activeRosterId!),
    enabled: Boolean(activeRosterId),
  });
  const { data: conflicts = [], isLoading } = useQuery({
    queryKey: ["conflicts", activeRosterId, mandatoryFilter, statusFilter],
    queryFn: () =>
      conflictsApi.list({
        roster_id: activeRosterId || undefined,
        is_mandatory: mandatoryFilter === "all" ? undefined : mandatoryFilter === "mandatory",
        resolution_status: statusFilter || undefined,
      }),
    enabled: Boolean(activeRosterId),
  });
  const { data: empData } = useQuery({ queryKey: ["employees-all"], queryFn: () => employeesApi.list({ page_size: 300 }) });
  const employees = empData?.items || [];

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ["conflicts"] });
    qc.invalidateQueries({ queryKey: ["coverage-summary"] });
    qc.invalidateQueries({ queryKey: ["rosters"] });
    qc.invalidateQueries({ queryKey: ["roster"] });
    qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    qc.invalidateQueries({ queryKey: ["dashboard-analytics"] });
  };

  const resolveMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: "RESOLVED" | "ACKNOWLEDGED" }) =>
      conflictsApi.resolve(id, { resolution_status: status, resolution_notes: "Reviewed by operations manager" }),
    onSuccess: () => {
      invalidate();
      toast.success("Conflict status updated");
      setActiveConflict(null);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const assignBackupMutation = useMutation({
    mutationFn: async (candidate: BackupRecommendation) => {
      if (!activeConflict || !activeRosterId) return;
      return rostersApi.addEntry(activeRosterId, {
        date: activeConflict.date,
        employee_id: candidate.employee_id,
        brand_id: activeConflict.brand_id,
        process_id: activeConflict.process_id,
        shift: "GENERAL",
        entry_status: "WORKING",
        notes: `Assigned via backup recommendation (${candidate.match_reason})`,
        dry_run: false,
      });
    },
    onSuccess: () => {
      invalidate();
      toast.success("Backup assigned and roster revalidated!");
      setActiveConflict(null);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const partialRegenMutation = useMutation({
    mutationFn: async (applyChanges: boolean) => {
      if (!activeRosterId || !regenEmpId) throw new Error("Select an employee first");
      const empIdNum = Number(regenEmpId);
      if (markUnavailFirst && applyChanges) {
        await availabilityApi.upsert({
          employee_id: empIdNum,
          date: regenDate,
          status: "UNAVAILABLE",
          reason: "Mid-month unavailability change (partial revalidation demo)",
        });
      }
      return rostersApi.regenerateAffected(activeRosterId, {
        dates: [regenDate],
        employee_id: empIdNum,
        apply_changes: applyChanges,
        auto_assign_backup: applyChanges,
        reason: "Mid-month employee unavailability handling",
      });
    },
    onSuccess: (res) => {
      setRegenResult(res);
      if (res.applied) invalidate();
      toast.success(res.summary);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const openConflictDetail = async (c: SchedulingConflict) => {
    setActiveConflict(c);
    setBackups([]);
    if (c.brand_id && c.process_id && activeRosterId) {
      setBackupsLoading(true);
      try {
        const recs = await rostersApi.backupRecommendations(activeRosterId, {
          target_date: c.date,
          brand_id: c.brand_id,
          process_id: c.process_id,
        });
        setBackups(recs);
      } catch {
        setBackups([]);
      } finally {
        setBackupsLoading(false);
      }
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Coverage & Conflicts</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Mandatory constraints block publication; soft preference warnings remain visible for manager review.
          </p>
        </div>
        <select
          value={activeRosterId ?? ""}
          onChange={(e) => setSelectedRosterId(Number(e.target.value))}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium"
        >
          {rosters.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name} · {r.mandatory_conflict_count} mandatory / {r.warning_count} warnings
            </option>
          ))}
        </select>
      </div>

      {/* Coverage KPIs */}
      {coverage && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
          <Card className="p-4">
            <p className="text-xs text-slate-500">Overall Coverage</p>
            <p className="text-2xl font-semibold text-slate-900 mt-1">{coverage.coverage_percentage.toFixed(1)}%</p>
          </Card>
          <Card className="p-4">
            <p className="text-xs text-slate-500">Required Slots</p>
            <p className="text-2xl font-semibold text-slate-900 mt-1">{coverage.total_required_slots}</p>
          </Card>
          <Card className="p-4">
            <p className="text-xs text-slate-500">Covered Slots</p>
            <p className="text-2xl font-semibold text-emerald-700 mt-1">{coverage.total_covered_slots}</p>
          </Card>
          <Card className="p-4">
            <p className="text-xs text-slate-500">Total Gap Slots</p>
            <p className={`text-2xl font-semibold mt-1 ${coverage.total_gap_slots > 0 ? "text-rose-700" : "text-emerald-700"}`}>
              {coverage.total_gap_slots}
            </p>
          </Card>
        </div>
      )}

      {/* Mid-Month Availability Change & Affected-Date Partial Regeneration Panel */}
      {isManager && activeRosterId && (
        <Card>
          <CardHeader
            title="Affected-Date Revalidation & Partial Regeneration"
            subtitle="Handle employee unavailability (e.g., Meera Menon on Brand Alpha or a Brand Gamma CS rep) without rebuilding the entire monthly roster."
          />
          <div className="p-4 space-y-3.5">
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Affected Employee</label>
                <select
                  value={regenEmpId}
                  onChange={(e) => setRegenEmpId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
                >
                  <option value="">Choose employee...</option>
                  {employees.filter((e) => e.is_active).map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.full_name} ({e.employee_code}) · {e.brand_names.join(", ") || "No brand"}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Affected Date</label>
                <input
                  type="date"
                  value={regenDate}
                  onChange={(e) => setRegenDate(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <label className="flex items-center gap-2 text-xs text-slate-700 pb-2">
                <input
                  type="checkbox"
                  checked={markUnavailFirst}
                  onChange={(e) => setMarkUnavailFirst(e.target.checked)}
                />
                Mark employee unavailable on Apply
              </label>
              <div className="flex gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  icon={<RefreshCw className="h-3.5 w-3.5" />}
                  disabled={!regenEmpId}
                  loading={partialRegenMutation.isPending}
                  onClick={() => partialRegenMutation.mutate(false)}
                >
                  Preview Impact
                </Button>
                <Button
                  size="sm"
                  icon={<Zap className="h-3.5 w-3.5" />}
                  disabled={!regenEmpId}
                  loading={partialRegenMutation.isPending}
                  onClick={() => partialRegenMutation.mutate(true)}
                >
                  Apply & Fill
                </Button>
              </div>
            </div>

            {regenResult && (
              <div className="rounded-lg border border-indigo-200 bg-indigo-50/40 p-3.5 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="font-semibold text-indigo-950">{regenResult.summary}</span>
                  <span className="text-indigo-800">
                    Coverage: {regenResult.coverage_before.toFixed(1)}% → {regenResult.coverage_after.toFixed(1)}%
                  </span>
                </div>
                <div className="space-y-2">
                  {regenResult.impacts.map((imp, idx) => (
                    <div key={idx} className="bg-white border border-slate-200 rounded-lg p-3 text-xs space-y-1">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-slate-900">
                          {imp.brand_name} / {imp.process_name} · {formatDate(imp.date)}
                        </span>
                        <Badge variant={imp.gap > 0 ? "danger" : "success"}>
                          {imp.covered_after}/{imp.required_staffing} Covered {imp.gap > 0 ? `(Gap: ${imp.gap})` : ""}
                        </Badge>
                      </div>
                      <p className="text-slate-600">{imp.note}</p>
                      {imp.recommended_backups.length > 0 && (
                        <p className="text-[11px] text-indigo-800">
                          Ranked backups:{" "}
                          {imp.recommended_backups
                            .slice(0, 3)
                            .map((b) => `${b.employee_name} (${b.employee_code}, score ${b.score})`)
                            .join(" · ")}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </Card>
      )}

      {/* Conflicts Table */}
      <Card className="overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <select
              value={mandatoryFilter}
              onChange={(e) => setMandatoryFilter(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white"
            >
              <option value="all">All Types (Mandatory & Warnings)</option>
              <option value="mandatory">Mandatory Violations Only</option>
              <option value="warning">Soft Warnings Only</option>
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white"
            >
              <option value="OPEN">Open</option>
              <option value="RESOLVED">Resolved</option>
              <option value="ACKNOWLEDGED">Acknowledged</option>
              <option value="">All Statuses</option>
            </select>
          </div>
          <span className="text-xs text-slate-500">{conflicts.length} conflict(s)</span>
        </div>

        {isLoading ? (
          <LoadingSpinner label="Loading conflicts..." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Brand / Process / Employee</th>
                  <th className="px-4 py-3">Description & Suggested Resolution</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {conflicts.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 text-xs whitespace-nowrap font-medium text-slate-900">
                      {formatDate(c.date)}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <Badge variant={severityVariant(c.severity)}>{c.severity}</Badge>
                      {c.is_mandatory && (
                        <span className="block text-[10px] text-rose-700 font-semibold mt-0.5 flex items-center gap-0.5">
                          <ShieldAlert className="h-3 w-3 inline" /> Mandatory
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-[11px] font-mono text-slate-600">{c.conflict_type}</td>
                    <td className="px-4 py-3 text-xs text-slate-700">
                      {c.brand_name && <p className="font-medium text-slate-900">{c.brand_name}</p>}
                      {c.process_code && <p className="text-indigo-700">{c.process_code} · {c.process_name}</p>}
                      {c.employee_name && <p className="text-slate-600">{c.employee_name}</p>}
                    </td>
                    <td className="px-4 py-3 text-xs max-w-md">
                      <p className="text-slate-900">{c.description}</p>
                      {c.suggested_resolution && (
                        <p className="text-slate-500 mt-1">{c.suggested_resolution}</p>
                      )}
                    </td>
                    <td className="px-4 py-3"><Badge variant={statusVariant(c.resolution_status)}>{c.resolution_status}</Badge></td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <Button variant="secondary" size="sm" onClick={() => openConflictDetail(c)}>
                        Inspect
                      </Button>
                    </td>
                  </tr>
                ))}
                {conflicts.length === 0 && (
                  <tr>
                    <td colSpan={7} className="px-4 py-10 text-center text-xs text-emerald-700">
                      <CheckCircle2 className="h-5 w-5 mx-auto mb-1.5" />
                      No conflicts match the selected filters.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Conflict Detail & Backup Recommendations Modal */}
      <Modal
        open={Boolean(activeConflict)}
        onClose={() => setActiveConflict(null)}
        title={`Conflict #${activeConflict?.id} · ${activeConflict?.conflict_type}`}
        subtitle={activeConflict ? `${formatDate(activeConflict.date)} · ${activeConflict.is_mandatory ? "Mandatory Constraint Violation" : "Soft Warning"}` : ""}
      >
        {activeConflict && (
          <div className="space-y-4 text-xs">
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3.5 space-y-1.5">
              <div className="flex items-center gap-2">
                <Badge variant={severityVariant(activeConflict.severity)}>{activeConflict.severity}</Badge>
                <Badge variant={statusVariant(activeConflict.resolution_status)}>{activeConflict.resolution_status}</Badge>
              </div>
              <p className="text-sm text-slate-900 font-medium">{activeConflict.description}</p>
              {activeConflict.suggested_resolution && <p className="text-slate-600">{activeConflict.suggested_resolution}</p>}
            </div>

            {activeConflict.brand_id && activeConflict.process_id && (
              <div className="space-y-2">
                <h4 className="font-semibold text-slate-900 text-xs">Eligible Backup Recommendations</h4>
                {backupsLoading ? (
                  <LoadingSpinner label="Searching eligible backups..." />
                ) : backups.length === 0 ? (
                  <p className="text-rose-700 bg-rose-50 border border-rose-200 rounded-lg p-3">
                    No eligible backup employee found with remaining capacity and compatible shift.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {backups.map((b) => (
                      <div key={b.employee_id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3">
                        <div>
                          <p className="font-semibold text-slate-900">
                            {b.employee_name} ({b.employee_code}) · Score {b.score}
                          </p>
                          <p className="text-slate-600 mt-0.5">{b.match_reason}</p>
                          <p className="text-[11px] text-slate-400">
                            {b.pod_name} · {b.current_assignments_on_date} slot(s) today · {b.weekly_days_worked}/{b.max_working_days_per_week} days this week
                          </p>
                        </div>
                        {isManager && (
                          <Button
                            size="sm"
                            icon={<UserPlus className="h-3.5 w-3.5" />}
                            loading={assignBackupMutation.isPending}
                            onClick={() => assignBackupMutation.mutate(b)}
                          >
                            Assign Backup
                          </Button>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
              {isManager && activeConflict.resolution_status === "OPEN" && (
                <>
                  <Button variant="secondary" onClick={() => resolveMutation.mutate({ id: activeConflict.id, status: "ACKNOWLEDGED" })}>
                    Acknowledge
                  </Button>
                  <Button onClick={() => resolveMutation.mutate({ id: activeConflict.id, status: "RESOLVED" })}>
                    Mark Resolved
                  </Button>
                </>
              )}
              <Button variant="secondary" onClick={() => setActiveConflict(null)}>Close</Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
