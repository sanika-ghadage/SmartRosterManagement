import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  History,
  Lock,
  Plus,
  RefreshCw,
  Send,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import {
  brandsApi,
  coverageApi,
  employeesApi,
  podsApi,
  processesApi,
  rostersApi,
} from "../api/endpoints";
import { extractErrorMessage } from "../api/client";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../contexts/ToastContext";
import { Badge, statusVariant } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Modal } from "../components/ui/Modal";
import { EmptyState, LoadingSpinner } from "../components/ui/StateViews";
import { EntryEditModal } from "../components/roster/EntryEditModal";
import type { RosterEntry } from "../types";
import { MONTHS, formatDate, getDayWeekday, getMonthDates, isSunday } from "../utils/formatters";

type ViewMode = "company" | "pod" | "brand" | "process" | "employee";

const STATUS_CELL_STYLES: Record<string, string> = {
  WORKING: "bg-indigo-50 text-indigo-900 border-indigo-200 hover:bg-indigo-100",
  WEEKLY_OFF: "bg-slate-100 text-slate-500 border-slate-200 hover:bg-slate-200",
  LEAVE: "bg-amber-50 text-amber-800 border-amber-200 hover:bg-amber-100",
  HOLIDAY: "bg-teal-50 text-teal-800 border-teal-200 hover:bg-teal-100",
  COMP_OFF: "bg-purple-50 text-purple-800 border-purple-200 hover:bg-purple-100",
  UNAVAILABLE: "bg-rose-50 text-rose-800 border-rose-300 hover:bg-rose-100",
};

const SHORT_STATUS: Record<string, string> = {
  WORKING: "W",
  WEEKLY_OFF: "WO",
  LEAVE: "LV",
  HOLIDAY: "PH",
  COMP_OFF: "CO",
  UNAVAILABLE: "UA",
};

export function RosterCalendarPage() {
  const { isManager } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [searchParams] = useSearchParams();

  const initialView = (searchParams.get("view") as ViewMode) || "company";
  const [viewMode, setViewMode] = useState<ViewMode>(initialView);
  const [selectedRosterId, setSelectedRosterId] = useState<number | null>(null);
  const [podFilter, setPodFilter] = useState(searchParams.get("podId") || "");
  const [brandFilter, setBrandFilter] = useState(searchParams.get("brandId") || "");
  const [processFilter, setProcessFilter] = useState("");
  const [empFilter, setEmpFilter] = useState(searchParams.get("employeeId") || "");

  const [genOpen, setGenOpen] = useState(false);
  const [logsOpen, setLogsOpen] = useState(false);
  const today = new Date();
  const [genForm, setGenForm] = useState({
    month: today.getMonth() + 1,
    year: today.getFullYear(),
    name: "",
    respect_max_weekly_days: true,
  });

  const [editModal, setEditModal] = useState<{
    open: boolean;
    entry: RosterEntry | null;
    date?: string;
    employeeId?: number;
  }>({ open: false, entry: null });

  const { data: rosters = [], isLoading: rostersLoading } = useQuery({
    queryKey: ["rosters"],
    queryFn: () => rostersApi.list(),
  });
  const activeRosterId = selectedRosterId ?? rosters[0]?.id ?? null;

  const { data: roster, isLoading: detailLoading } = useQuery({
    queryKey: ["roster", activeRosterId],
    queryFn: () => rostersApi.get(activeRosterId!),
    enabled: Boolean(activeRosterId),
  });
  const { data: coverage } = useQuery({
    queryKey: ["coverage-summary", activeRosterId],
    queryFn: () => coverageApi.summary(activeRosterId!),
    enabled: Boolean(activeRosterId),
  });
  const { data: pods = [] } = useQuery({ queryKey: ["pods"], queryFn: podsApi.list });
  const { data: brands = [] } = useQuery({ queryKey: ["brands"], queryFn: brandsApi.list });
  const { data: processes = [] } = useQuery({ queryKey: ["processes"], queryFn: processesApi.list });
  const { data: empData } = useQuery({ queryKey: ["employees-all"], queryFn: () => employeesApi.list({ page_size: 300 }) });
  const employees = useMemo(() => empData?.items || [], [empData]);

  const generateMutation = useMutation({
    mutationFn: () =>
      rostersApi.generate({
        month: Number(genForm.month),
        year: Number(genForm.year),
        name: genForm.name || undefined,
        respect_max_weekly_days: genForm.respect_max_weekly_days,
      }),
    onSuccess: (created) => {
      qc.invalidateQueries({ queryKey: ["rosters"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      qc.invalidateQueries({ queryKey: ["dashboard-analytics"] });
      setSelectedRosterId(created.id);
      setGenOpen(false);
      toast.success(
        `Generated ${created.name} · ${created.coverage_percentage.toFixed(1)}% coverage · ${created.mandatory_conflict_count} mandatory conflict(s)`
      );
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const validateMutation = useMutation({
    mutationFn: () => rostersApi.validate(activeRosterId!),
    onSuccess: (res: any) => {
      qc.invalidateQueries({ queryKey: ["roster", activeRosterId] });
      qc.invalidateQueries({ queryKey: ["rosters"] });
      qc.invalidateQueries({ queryKey: ["coverage-summary", activeRosterId] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      toast.success(
        `Validation complete: ${res.mandatory_conflict_count} mandatory conflict(s), ${res.warning_count} warning(s)`
      );
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const publishMutation = useMutation({
    mutationFn: () => rostersApi.publish(activeRosterId!),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["roster", activeRosterId] });
      qc.invalidateQueries({ queryKey: ["rosters"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      toast.success("Roster published successfully!");
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const monthDates = useMemo(() => {
    if (!roster) return [];
    return getMonthDates(roster.year, roster.month);
  }, [roster]);

  const filteredEntries = useMemo(() => {
    if (!roster) return [];
    return roster.entries.filter((e) => {
      if (podFilter && e.pod_id !== Number(podFilter)) return false;
      if (brandFilter && e.brand_id !== Number(brandFilter) && e.entry_status === "WORKING") return false;
      if (processFilter && e.process_id !== Number(processFilter) && e.entry_status === "WORKING") return false;
      if (empFilter && e.employee_id !== Number(empFilter)) return false;
      return true;
    });
  }, [roster, podFilter, brandFilter, processFilter, empFilter]);

  const gapSet = useMemo(() => {
    const s = new Set<string>();
    (roster?.conflicts || []).forEach((c) => {
      if (c.is_mandatory && c.resolution_status === "OPEN") {
        s.add(`${c.date}|${c.brand_id ?? ""}|${c.process_id ?? ""}`);
        s.add(`${c.date}|emp|${c.employee_id ?? ""}`);
      }
    });
    return s;
  }, [roster]);

  // Index entries by employee & date for company/pod/employee matrix
  const empDateMap = useMemo(() => {
    const m = new Map<string, RosterEntry[]>();
    filteredEntries.forEach((e) => {
      const k = `${e.employee_id}|${e.date}`;
      const arr = m.get(k) || [];
      arr.push(e);
      m.set(k, arr);
    });
    return m;
  }, [filteredEntries]);

  // Index entries by brand|process|date for brand & process views
  const bpDateMap = useMemo(() => {
    const m = new Map<string, RosterEntry[]>();
    (roster?.entries || []).forEach((e) => {
      if (e.entry_status === "WORKING" && e.brand_id && e.process_id) {
        const k = `${e.brand_id}|${e.process_id}|${e.date}`;
        const arr = m.get(k) || [];
        arr.push(e);
        m.set(k, arr);
      }
    });
    return m;
  }, [roster]);

  const activeEmployees = useMemo(() => {
    let list = employees.filter((e) => e.is_active);
    if (podFilter) list = list.filter((e) => e.pod_id === Number(podFilter));
    if (empFilter) list = list.filter((e) => e.id === Number(empFilter));
    return list;
  }, [employees, podFilter, empFilter]);

  const activeBrandProcesses = useMemo(() => {
    const pairs = new Map<string, { brandId: number; brandName: string; processId: number; processCode: string; processName: string }>();
    (roster?.entries || []).forEach((e) => {
      if (e.brand_id && e.process_id) {
        if (brandFilter && e.brand_id !== Number(brandFilter)) return;
        if (processFilter && e.process_id !== Number(processFilter)) return;
        const k = `${e.brand_id}|${e.process_id}`;
        if (!pairs.has(k)) {
          pairs.set(k, {
            brandId: e.brand_id,
            brandName: e.brand_name || "",
            processId: e.process_id,
            processCode: e.process_code || "",
            processName: e.process_name || "",
          });
        }
      }
    });
    // Also include brand-process conflicts that have 0 working entries
    (roster?.conflicts || []).forEach((c) => {
      if (c.brand_id && c.process_id) {
        if (brandFilter && c.brand_id !== Number(brandFilter)) return;
        if (processFilter && c.process_id !== Number(processFilter)) return;
        const k = `${c.brand_id}|${c.process_id}`;
        if (!pairs.has(k)) {
          pairs.set(k, {
            brandId: c.brand_id,
            brandName: c.brand_name || "",
            processId: c.process_id,
            processCode: c.process_code || "",
            processName: c.process_name || "",
          });
        }
      }
    });
    return Array.from(pairs.values()).sort((a, b) => a.brandName.localeCompare(b.brandName) || a.processCode.localeCompare(b.processCode));
  }, [roster, brandFilter, processFilter]);

  const selectedEmployeeId = empFilter ? Number(empFilter) : activeEmployees[0]?.id;

  if (rostersLoading) return <LoadingSpinner label="Loading rosters..." />;

  return (
    <div className="space-y-4">
      {/* Header & Lifecycle Actions */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Roster Calendar</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Generate, inspect across 5 stakeholder views, manually edit with impact preview, validate, and publish
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={activeRosterId ?? ""}
            onChange={(e) => setSelectedRosterId(Number(e.target.value))}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium"
          >
            {rosters.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name} · {r.status} ({r.coverage_percentage.toFixed(1)}%)
              </option>
            ))}
          </select>
          {isManager && (
            <>
              <Button variant="secondary" size="sm" icon={<Sparkles className="h-3.5 w-3.5" />} onClick={() => setGenOpen(true)}>
                Generate Month
              </Button>
              {roster && (
                <>
                  <Button variant="secondary" size="sm" icon={<RefreshCw className="h-3.5 w-3.5" />} loading={validateMutation.isPending} onClick={() => validateMutation.mutate()}>
                    Validate
                  </Button>
                  <Button variant="secondary" size="sm" icon={<History className="h-3.5 w-3.5" />} onClick={() => setLogsOpen(true)}>
                    Audit Log ({roster.change_logs.length})
                  </Button>
                  <Button
                    size="sm"
                    variant={roster.mandatory_conflict_count > 0 ? "secondary" : "primary"}
                    className={roster.mandatory_conflict_count > 0 ? "border-rose-300 text-rose-700 hover:bg-rose-50" : undefined}
                    icon={roster.mandatory_conflict_count > 0 ? <Lock className="h-3.5 w-3.5" /> : <Send className="h-3.5 w-3.5" />}
                    loading={publishMutation.isPending}
                    onClick={() => publishMutation.mutate()}
                    title={roster.mandatory_conflict_count > 0 ? "Resolve mandatory conflicts before publishing" : "Publish validated roster"}
                  >
                    {roster.mandatory_conflict_count > 0 ? "Publish (Blocked)" : "Publish"}
                  </Button>
                </>
              )}
            </>
          )}
        </div>
      </div>

      {!roster ? (
        <EmptyState
          title="No monthly roster generated yet"
          description="Use the deterministic constraint-aware scheduling engine to generate your first monthly roster."
          action={isManager ? <Button onClick={() => setGenOpen(true)}>Generate Monthly Roster</Button> : undefined}
        />
      ) : (
        <>
          {/* Roster Status Banner */}
          <Card className="p-3.5 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3 text-xs">
              <Badge variant={statusVariant(roster.status)}>{roster.status}</Badge>
              <span className="font-medium text-slate-900">
                {MONTHS[roster.month - 1]} {roster.year} · v{roster.version}
              </span>
              <span className="text-slate-600">
                Coverage: <strong className="text-slate-900">{roster.coverage_percentage.toFixed(1)}%</strong> ({roster.total_covered_slots}/{roster.total_required_slots} slots)
              </span>
              <span className={roster.mandatory_conflict_count > 0 ? "text-rose-700 font-medium flex items-center gap-1" : "text-emerald-700 font-medium flex items-center gap-1"}>
                {roster.mandatory_conflict_count > 0 ? (
                  <><ShieldAlert className="h-3.5 w-3.5" /> {roster.mandatory_conflict_count} mandatory conflict(s) block publishing</>
                ) : (
                  <><CheckCircle2 className="h-3.5 w-3.5" /> 0 mandatory conflicts — ready to publish</>
                )}
              </span>
              <span className="text-slate-500">{roster.warning_count} soft warning(s)</span>
            </div>
            {isManager && (
              <Button variant="secondary" size="sm" icon={<Plus className="h-3.5 w-3.5" />} onClick={() => setEditModal({ open: true, entry: null, date: monthDates[0] })}>
                Add Manual Entry
              </Button>
            )}
          </Card>

          {/* 5 Stakeholder View Tabs + Filters */}
          <Card className="p-3 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-2.5">
              <div className="flex flex-wrap gap-1">
                {([
                  ["company", "Company-Wide"],
                  ["pod", "Pod-Wise"],
                  ["brand", "Brand-Wise"],
                  ["process", "Process-Wise"],
                  ["employee", "Employee-Wise"],
                ] as Array<[ViewMode, string]>).map(([mode, label]) => (
                  <button
                    key={mode}
                    onClick={() => setViewMode(mode)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                      viewMode === mode
                        ? "bg-indigo-900 text-white"
                        : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
              <div className="flex flex-wrap items-center gap-2 text-[11px]">
                <span className="inline-flex items-center gap-1"><span className="w-3 h-3 rounded bg-indigo-100 border border-indigo-300" /> W: Working</span>
                <span className="inline-flex items-center gap-1"><span className="w-3 h-3 rounded bg-slate-100 border border-slate-300" /> WO: Weekly Off</span>
                <span className="inline-flex items-center gap-1"><span className="w-3 h-3 rounded bg-amber-100 border border-amber-300" /> LV: Leave</span>
                <span className="inline-flex items-center gap-1"><span className="w-3 h-3 rounded bg-teal-100 border border-teal-300" /> PH: Holiday</span>
                <span className="inline-flex items-center gap-1"><span className="w-3 h-3 rounded bg-purple-100 border border-purple-300" /> CO: Comp-Off</span>
                <span className="inline-flex items-center gap-1"><span className="w-3 h-3 rounded bg-rose-100 border border-rose-400" /> GAP/UA</span>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
              <select value={podFilter} onChange={(e) => setPodFilter(e.target.value)} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white">
                <option value="">All Pods</option>
                {pods.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
              <select value={brandFilter} onChange={(e) => setBrandFilter(e.target.value)} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white">
                <option value="">All Brands</option>
                {brands.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
              </select>
              <select value={processFilter} onChange={(e) => setProcessFilter(e.target.value)} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white">
                <option value="">All Processes</option>
                {processes.map((p) => <option key={p.id} value={p.id}>{p.code} · {p.name}</option>)}
              </select>
              <select value={empFilter} onChange={(e) => setEmpFilter(e.target.value)} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white">
                <option value="">All Employees</option>
                {employees.map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.employee_code})</option>)}
              </select>
            </div>
          </Card>

          {detailLoading ? (
            <LoadingSpinner label="Rendering roster matrix..." />
          ) : viewMode === "company" || viewMode === "pod" ? (
            /* A. Company-Wide & B. Pod-Wise Matrix */
            <div className="space-y-4">
              {(viewMode === "pod" ? pods.filter((p) => !podFilter || p.id === Number(podFilter)) : [null]).map((podGroup) => {
                const rows = podGroup ? activeEmployees.filter((e) => e.pod_id === podGroup.id) : activeEmployees;
                if (rows.length === 0) return null;
                return (
                  <Card key={podGroup ? podGroup.id : "all"} className="overflow-hidden">
                    {podGroup && (
                      <div className="px-4 py-2.5 bg-slate-50 border-b border-slate-200 flex items-center justify-between text-xs">
                        <span className="font-semibold text-slate-900">
                          {podGroup.name} ({podGroup.code}) · Lead: {podGroup.pod_lead_name || "Unassigned"}
                        </span>
                        <span className="text-slate-500">{rows.length} member(s)</span>
                      </div>
                    )}
                    <div className="overflow-x-auto">
                      <table className="w-full text-xs border-collapse">
                        <thead>
                          <tr className="bg-slate-50 border-b border-slate-200">
                            <th className="sticky left-0 z-10 bg-slate-50 border-r border-slate-200 px-3 py-2 text-left font-semibold text-slate-700 min-w-[190px]">
                              Employee
                            </th>
                            {monthDates.map((d) => (
                              <th
                                key={d}
                                className={`px-1 py-1.5 text-center font-medium min-w-[40px] border-r border-slate-100 ${
                                  isSunday(d) ? "bg-amber-50/70 text-amber-900" : "text-slate-600"
                                }`}
                              >
                                <div>{Number(d.slice(8))}</div>
                                <div className="text-[10px] font-normal">{getDayWeekday(d)}</div>
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {rows.map((emp) => (
                            <tr key={emp.id} className="hover:bg-slate-50/50">
                              <td className="sticky left-0 z-10 bg-white border-r border-slate-200 px-3 py-2">
                                <div className="font-medium text-slate-900 truncate max-w-[175px]">
                                  {emp.full_name}
                                  {emp.is_pod_lead && <span className="ml-1 text-[10px] text-indigo-700 font-semibold">(Lead)</span>}
                                </div>
                                <div className="text-[10px] text-slate-500 truncate max-w-[175px]">{emp.employee_code} · {emp.pod_name}</div>
                              </td>
                              {monthDates.map((d) => {
                                const dayEntries = empDateMap.get(`${emp.id}|${d}`) || [];
                                const first = dayEntries[0];
                                const hasConflict = gapSet.has(`${d}|emp|${emp.id}`);
                                if (!first) {
                                  return (
                                    <td key={d} className="px-0.5 py-1 text-center border-r border-slate-100">
                                      <button
                                        onClick={() => isManager && setEditModal({ open: true, entry: null, date: d, employeeId: emp.id })}
                                        className="w-8 h-7 rounded text-[10px] text-slate-300 hover:bg-slate-100"
                                      >
                                        ·
                                      </button>
                                    </td>
                                  );
                                }
                                const label =
                                  first.entry_status === "WORKING"
                                    ? dayEntries.length > 1
                                      ? `${dayEntries.length}P`
                                      : first.process_code || "W"
                                    : SHORT_STATUS[first.entry_status];
                                return (
                                  <td key={d} className="px-0.5 py-1 text-center border-r border-slate-100">
                                    <button
                                      onClick={() => isManager && setEditModal({ open: true, entry: first })}
                                      title={dayEntries
                                        .map((e) =>
                                          e.entry_status === "WORKING"
                                            ? `${e.brand_name} / ${e.process_code} (${e.shift})`
                                            : `${e.entry_status}: ${e.notes || ""}`
                                        )
                                        .join("\n")}
                                      className={`w-8 h-7 rounded border text-[10px] font-semibold transition-colors ${
                                        STATUS_CELL_STYLES[first.entry_status]
                                      } ${hasConflict ? "ring-2 ring-rose-500" : ""}`}
                                    >
                                      {label}
                                    </button>
                                  </td>
                                );
                              })}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </Card>
                );
              })}
            </div>
          ) : viewMode === "brand" || viewMode === "process" ? (
            /* C. Brand-Wise & D. Process-Wise Coverage Matrix */
            <Card className="overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-xs border-collapse">
                  <thead>
                    <tr className="bg-slate-50 border-b border-slate-200">
                      <th className="sticky left-0 z-10 bg-slate-50 border-r border-slate-200 px-3 py-2 text-left font-semibold text-slate-700 min-w-[230px]">
                        {viewMode === "brand" ? "Brand · Process" : "Process · Brand"}
                      </th>
                      {monthDates.map((d) => (
                        <th
                          key={d}
                          className={`px-1 py-1.5 text-center font-medium min-w-[42px] border-r border-slate-100 ${
                            isSunday(d) ? "bg-amber-50/70 text-amber-900" : "text-slate-600"
                          }`}
                        >
                          <div>{Number(d.slice(8))}</div>
                          <div className="text-[10px] font-normal">{getDayWeekday(d)}</div>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(viewMode === "process"
                      ? [...activeBrandProcesses].sort((a, b) => a.processCode.localeCompare(b.processCode) || a.brandName.localeCompare(b.brandName))
                      : activeBrandProcesses
                    ).map((bp) => (
                      <tr key={`${bp.brandId}|${bp.processId}`}>
                        <td className="sticky left-0 z-10 bg-white border-r border-slate-200 px-3 py-2">
                          {viewMode === "brand" ? (
                            <>
                              <p className="font-medium text-slate-900 truncate max-w-[215px]">{bp.brandName}</p>
                              <p className="text-[10px] text-indigo-700 font-semibold">{bp.processCode} · {bp.processName}</p>
                            </>
                          ) : (
                            <>
                              <p className="font-semibold text-indigo-900">{bp.processCode} · {bp.processName}</p>
                              <p className="text-[10px] text-slate-600 truncate max-w-[215px]">{bp.brandName}</p>
                            </>
                          )}
                        </td>
                        {monthDates.map((d) => {
                          const assigned = bpDateMap.get(`${bp.brandId}|${bp.processId}|${d}`) || [];
                          const hasGap = gapSet.has(`${d}|${bp.brandId}|${bp.processId}`);
                          if (hasGap) {
                            return (
                              <td key={d} className="px-0.5 py-1 text-center border-r border-slate-100">
                                <button
                                  onClick={() => isManager && setEditModal({ open: true, entry: null, date: d })}
                                  title={`Coverage Gap on ${d} (${assigned.length} assigned)`}
                                  className="w-9 h-7 rounded border border-rose-400 bg-rose-100 text-rose-800 text-[10px] font-bold"
                                >
                                  GAP
                                </button>
                              </td>
                            );
                          }
                          if (assigned.length === 0) {
                            return (
                              <td key={d} className="px-0.5 py-1 text-center border-r border-slate-100 text-[10px] text-slate-300">
                                —
                              </td>
                            );
                          }
                          return (
                            <td key={d} className="px-0.5 py-1 text-center border-r border-slate-100">
                              <button
                                onClick={() => isManager && setEditModal({ open: true, entry: assigned[0] })}
                                title={assigned.map((a) => `${a.employee_name} (${a.shift})`).join("\n")}
                                className="w-9 h-7 rounded border border-emerald-200 bg-emerald-50 text-emerald-800 text-[10px] font-semibold"
                              >
                                {assigned.length}
                              </button>
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {coverage && (
                <div className="px-4 py-2.5 bg-slate-50 border-t border-slate-200 text-xs text-slate-600 flex flex-wrap gap-4">
                  <span>Total Required Slots: <strong>{coverage.total_required_slots}</strong></span>
                  <span>Covered Slots: <strong className="text-emerald-700">{coverage.total_covered_slots}</strong></span>
                  <span>Gaps: <strong className="text-rose-700">{coverage.total_gap_slots}</strong></span>
                </div>
              )}
            </Card>
          ) : (
            /* E. Employee-Wise Detailed Monthly Calendar */
            <Card className="p-4 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">
                    Individual Schedule: {employees.find((e) => e.id === selectedEmployeeId)?.full_name || "Select Employee"}
                  </h3>
                  <p className="text-xs text-slate-500">Click any date tile to modify shift, brand/process, or mark off/leave</p>
                </div>
                <select
                  value={selectedEmployeeId ?? ""}
                  onChange={(e) => setEmpFilter(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white"
                >
                  {employees.map((e) => (
                    <option key={e.id} value={e.id}>{e.full_name} ({e.employee_code})</option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-2.5">
                {monthDates.map((d) => {
                  const entries = (roster.entries || []).filter((e) => e.employee_id === selectedEmployeeId && e.date === d);
                  const first = entries[0];
                  return (
                    <div
                      key={d}
                      onClick={() => isManager && setEditModal({ open: true, entry: first || null, date: d, employeeId: selectedEmployeeId })}
                      className={`rounded-lg border p-2.5 min-h-[96px] text-xs cursor-pointer transition-colors ${
                        first ? STATUS_CELL_STYLES[first.entry_status] : "bg-white border-slate-200"
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1.5 font-semibold">
                        <span>{Number(d.slice(8))} {MONTHS[roster.month - 1].slice(0, 3)}</span>
                        <span className="text-[10px] opacity-75">{getDayWeekday(d)}</span>
                      </div>
                      {entries.length === 0 ? (
                        <p className="text-[10px] text-slate-400">No entry</p>
                      ) : (
                        <div className="space-y-1">
                          {entries.map((en) => (
                            <div key={en.id} className="leading-tight">
                              {en.entry_status === "WORKING" ? (
                                <p className="text-[10px] font-medium">
                                  {en.process_code} · {en.brand_name?.split(" (")[0]}
                                  <span className="block opacity-70">{en.shift}</span>
                                </p>
                              ) : (
                                <p className="text-[10px] font-semibold">{en.entry_status.replace("_", " ")}</p>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </Card>
          )}
        </>
      )}

      {/* Generate Monthly Roster Modal */}
      <Modal open={genOpen} onClose={() => setGenOpen(false)} title="Generate Monthly Roster" subtitle="Deterministic constraint-aware greedy scheduler respecting calendars, leaves, holidays, and weekly offs" size="md">
        <div className="space-y-3.5">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Month</label>
              <select value={genForm.month} onChange={(e) => setGenForm({ ...genForm, month: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
                {MONTHS.map((m, idx) => <option key={m} value={idx + 1}>{m}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Year</label>
              <input type="number" min={2024} max={2035} value={genForm.year} onChange={(e) => setGenForm({ ...genForm, year: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Roster Label (optional)</label>
            <input value={genForm.name} onChange={(e) => setGenForm({ ...genForm, name: e.target.value })} placeholder="e.g. January 2027 Ops Roster" className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
          </div>
          <label className="flex items-start gap-2 text-xs text-slate-700">
            <input type="checkbox" className="mt-0.5" checked={genForm.respect_max_weekly_days} onChange={(e) => setGenForm({ ...genForm, respect_max_weekly_days: e.target.checked })} />
            <span>Enforce max working days per week (gives fair weekly offs and flags under-resourced 365-day single-resource brands honestly)</span>
          </label>
          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <Button variant="secondary" onClick={() => setGenOpen(false)}>Cancel</Button>
            <Button icon={<Sparkles className="h-4 w-4" />} onClick={() => generateMutation.mutate()} loading={generateMutation.isPending}>
              Run Generator
            </Button>
          </div>
        </div>
      </Modal>

      {/* Audit History Modal */}
      <Modal open={logsOpen} onClose={() => setLogsOpen(false)} title="Roster Audit History" subtitle="Every generation, manual edit, partial regeneration, validation, and publication event">
        <div className="space-y-2.5">
          {(roster?.change_logs || []).map((log) => (
            <div key={log.id} className="rounded-lg border border-slate-200 p-3 text-xs">
              <div className="flex items-center justify-between gap-2 mb-1">
                <Badge variant="navy">{log.action}</Badge>
                <span className="text-slate-400">{formatDate(log.created_at)} · {log.actor_name}</span>
              </div>
              <p className="text-slate-800">{log.summary}</p>
            </div>
          ))}
        </div>
      </Modal>

      {roster && (
        <EntryEditModal
          open={editModal.open}
          onClose={() => setEditModal({ open: false, entry: null })}
          rosterId={roster.id}
          entry={editModal.entry}
          defaultDate={editModal.date}
          defaultEmployeeId={editModal.employeeId}
          employees={employees}
          brands={brands}
          processes={processes}
        />
      )}
    </div>
  );
}
