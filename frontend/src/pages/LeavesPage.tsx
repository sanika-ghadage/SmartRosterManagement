import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronLeft, ChevronRight, Plus, Trash2, X } from "lucide-react";
import { availabilityApi, employeesApi, leavesApi } from "../api/endpoints";
import { extractErrorMessage } from "../api/client";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../contexts/ToastContext";
import { Badge, statusVariant } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Modal } from "../components/ui/Modal";
import { LoadingSpinner } from "../components/ui/StateViews";
import type { AvailabilityStatus, LeaveType } from "../types";
import { MONTHS, WEEKDAYS_SHORT, formatDate } from "../utils/formatters";

const LEAVE_PILL_STYLE: Record<string, string> = {
  APPROVED: "bg-emerald-50 text-emerald-800 border-emerald-200",
  PENDING: "bg-amber-50 text-amber-800 border-amber-200",
  REJECTED: "bg-rose-50 text-rose-700 border-rose-200 line-through opacity-75",
  CANCELLED: "bg-slate-100 text-slate-500 border-slate-200 line-through",
};

export function LeavesPage() {
  const { isManager } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();

  const [tab, setTab] = useState<"leaves" | "calendar" | "comp_offs" | "availability">("leaves");
  const [statusFilter, setStatusFilter] = useState("");
  const [leaveModalOpen, setLeaveModalOpen] = useState(false);
  const [compModalOpen, setCompModalOpen] = useState(false);
  const [availModalOpen, setAvailModalOpen] = useState(false);

  const now = new Date();
  const [calMonth, setCalMonth] = useState(now.getMonth()); // 0..11
  const [calYear, setCalYear] = useState(now.getFullYear());

  const today = now.toISOString().split("T")[0];
  const [leaveForm, setLeaveForm] = useState({ employee_id: "", leave_type: "CASUAL" as LeaveType, start_date: today, end_date: today, reason: "" });
  const [compForm, setCompForm] = useState({ employee_id: "", earned_date: today, expiry_date: "", reason: "" });
  const [availForm, setAvailForm] = useState({ employee_id: "", date: today, status: "UNAVAILABLE" as AvailabilityStatus, reason: "" });

  const { data: empData } = useQuery({ queryKey: ["employees-all"], queryFn: () => employeesApi.list({ page_size: 300 }) });
  const employees = empData?.items || [];

  const { data: leaves = [], isLoading: leavesLoading } = useQuery({
    queryKey: ["leaves", statusFilter],
    queryFn: () => leavesApi.list({ status: statusFilter || undefined }),
  });
  const { data: allLeaves = [] } = useQuery({
    queryKey: ["leaves-calendar-all"],
    queryFn: () => leavesApi.list({}),
    enabled: tab === "calendar",
  });
  const { data: compOffs = [] } = useQuery({ queryKey: ["comp-offs"], queryFn: () => leavesApi.listCompOffs() });
  const { data: overrides = [] } = useQuery({ queryKey: ["availability-all"], queryFn: () => availabilityApi.list() });

  const invalidateAll = () => {
    qc.invalidateQueries({ queryKey: ["leaves"] });
    qc.invalidateQueries({ queryKey: ["leaves-calendar-all"] });
    qc.invalidateQueries({ queryKey: ["comp-offs"] });
    qc.invalidateQueries({ queryKey: ["availability-all"] });
    qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    qc.invalidateQueries({ queryKey: ["dashboard-analytics"] });
    qc.invalidateQueries({ queryKey: ["conflicts"] });
    qc.invalidateQueries({ queryKey: ["roster"] });
  };

  const createLeave = useMutation({
    mutationFn: () => leavesApi.create({ ...leaveForm, employee_id: Number(leaveForm.employee_id) }),
    onSuccess: () => {
      invalidateAll();
      toast.success("Leave request created (pending approval)");
      setLeaveModalOpen(false);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const decideLeave = useMutation({
    mutationFn: ({ id, action }: { id: number; action: "approve" | "reject" | "cancel" }) =>
      action === "approve"
        ? leavesApi.approve(id)
        : action === "reject"
          ? leavesApi.reject(id, "Operational coverage constraint")
          : leavesApi.cancel(id),
    onSuccess: (_, vars) => {
      invalidateAll();
      toast.success(
        vars.action === "approve"
          ? "Leave approved & active draft rosters revalidated for conflicts!"
          : `Leave ${vars.action}ed`
      );
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const createCompOff = useMutation({
    mutationFn: () =>
      leavesApi.createCompOff({
        employee_id: Number(compForm.employee_id),
        earned_date: compForm.earned_date,
        expiry_date: compForm.expiry_date || null,
        reason: compForm.reason || null,
      }),
    onSuccess: () => {
      invalidateAll();
      toast.success("Comp-off granted");
      setCompModalOpen(false);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const upsertAvail = useMutation({
    mutationFn: () =>
      availabilityApi.upsert({
        employee_id: Number(availForm.employee_id),
        date: availForm.date,
        status: availForm.status,
        reason: availForm.reason || null,
      }),
    onSuccess: () => {
      invalidateAll();
      toast.success("Availability updated & draft rosters revalidated immediately");
      setAvailModalOpen(false);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const removeAvail = useMutation({
    mutationFn: (id: number) => availabilityApi.remove(id),
    onSuccess: () => {
      invalidateAll();
      toast.success("Availability override cleared");
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  // Build Monday-first calendar cells for the active (calYear, calMonth)
  const calendarCells = useMemo(() => {
    const firstJsDay = new Date(calYear, calMonth, 1).getDay(); // 0=Sun..6=Sat
    const leadingBlanks = (firstJsDay + 6) % 7; // Mon=0..Sun=6
    const daysInMonth = new Date(calYear, calMonth + 1, 0).getDate();
    const cells: Array<string | null> = Array(leadingBlanks).fill(null);
    for (let d = 1; d <= daysInMonth; d++) {
      cells.push(`${calYear}-${String(calMonth + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`);
    }
    while (cells.length % 7 !== 0) cells.push(null);
    return cells;
  }, [calYear, calMonth]);

  const leavesByDate = useMemo(() => {
    const map = new Map<string, typeof allLeaves>();
    allLeaves.forEach((lv) => {
      let cur = new Date(`${lv.start_date}T00:00:00`);
      const end = new Date(`${lv.end_date}T00:00:00`);
      while (cur <= end) {
        const key = `${cur.getFullYear()}-${String(cur.getMonth() + 1).padStart(2, "0")}-${String(cur.getDate()).padStart(2, "0")}`;
        const list = map.get(key) || [];
        list.push(lv);
        map.set(key, list);
        cur = new Date(cur.getFullYear(), cur.getMonth(), cur.getDate() + 1);
      }
    });
    return map;
  }, [allLeaves]);

  const stepMonth = (delta: number) => {
    const next = new Date(calYear, calMonth + delta, 1);
    setCalYear(next.getFullYear());
    setCalMonth(next.getMonth());
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Leave & Availability Management</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Only <strong>approved</strong> leaves block allocation; pending leaves trigger planning-risk warnings.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" icon={<Plus className="h-4 w-4" />} onClick={() => {
            setAvailForm({ employee_id: employees[0] ? String(employees[0].id) : "", date: today, status: "UNAVAILABLE", reason: "" });
            setAvailModalOpen(true);
          }}>
            Mark Availability
          </Button>
          {isManager && (
            <Button variant="secondary" size="sm" icon={<Plus className="h-4 w-4" />} onClick={() => {
              setCompForm({ employee_id: employees[0] ? String(employees[0].id) : "", earned_date: today, expiry_date: "", reason: "" });
              setCompModalOpen(true);
            }}>
              Grant Comp-Off
            </Button>
          )}
          <Button size="sm" icon={<Plus className="h-4 w-4" />} onClick={() => {
            setLeaveForm({ employee_id: employees[0] ? String(employees[0].id) : "", leave_type: "CASUAL", start_date: today, end_date: today, reason: "" });
            setLeaveModalOpen(true);
          }}>
            Request Leave
          </Button>
        </div>
      </div>

      {/* Sub-navigation Tabs */}
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200">
        {[
          { key: "leaves", label: `Leave Requests (${leaves.length})` },
          { key: "calendar", label: "Leave Calendar" },
          { key: "comp_offs", label: `Comp-Offs (${compOffs.length})` },
          { key: "availability", label: `Availability Overrides (${overrides.length})` },
        ].map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key as any)}
            className={`px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
              tab === t.key ? "border-indigo-900 text-indigo-900" : "border-transparent text-slate-500 hover:text-slate-800"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "leaves" && (
        <Card className="overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between">
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white">
              <option value="">All Statuses</option>
              <option value="PENDING">Pending</option>
              <option value="APPROVED">Approved</option>
              <option value="REJECTED">Rejected</option>
              <option value="CANCELLED">Cancelled</option>
            </select>
          </div>
          {leavesLoading ? (
            <LoadingSpinner />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
                  <tr>
                    <th className="px-4 py-3">Employee</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3">Dates</th>
                    <th className="px-4 py-3">Reason</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {leaves.map((lv) => (
                    <tr key={lv.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3">
                        <p className="font-medium text-slate-900">{lv.employee_name}</p>
                        <p className="text-xs text-slate-500">{lv.employee_code} · {lv.pod_name || "—"}</p>
                      </td>
                      <td className="px-4 py-3"><Badge variant="navy">{lv.leave_type}</Badge></td>
                      <td className="px-4 py-3 text-xs whitespace-nowrap">
                        <p className="font-medium text-slate-800">{formatDate(lv.start_date)} – {formatDate(lv.end_date)}</p>
                        <p className="text-slate-500">{lv.days_count} day(s)</p>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600 max-w-xs">{lv.reason || "—"}</td>
                      <td className="px-4 py-3">
                        <Badge variant={statusVariant(lv.status)}>{lv.status}</Badge>
                        {lv.approved_by_name && <p className="text-[11px] text-slate-400 mt-0.5">by {lv.approved_by_name}</p>}
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap">
                        {isManager && lv.status === "PENDING" && (
                          <div className="inline-flex gap-1.5">
                            <Button size="sm" variant="secondary" icon={<Check className="h-3.5 w-3.5 text-emerald-700" />} onClick={() => decideLeave.mutate({ id: lv.id, action: "approve" })}>
                              Approve
                            </Button>
                            <Button size="sm" variant="secondary" icon={<X className="h-3.5 w-3.5 text-rose-700" />} onClick={() => decideLeave.mutate({ id: lv.id, action: "reject" })}>
                              Reject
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
      )}

      {tab === "calendar" && (
        <Card className="p-4 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <Button variant="secondary" size="sm" onClick={() => stepMonth(-1)} aria-label="Previous month">
                <ChevronLeft className="h-4 w-4" />
              </Button>
              <h3 className="text-sm font-semibold text-slate-900 min-w-[140px] text-center">
                {MONTHS[calMonth]} {calYear}
              </h3>
              <Button variant="secondary" size="sm" onClick={() => stepMonth(1)} aria-label="Next month">
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
            <div className="flex flex-wrap gap-3 text-[11px] text-slate-600">
              <span className="inline-flex items-center gap-1"><span className="w-3 h-3 rounded bg-emerald-100 border border-emerald-300" /> Approved (blocks)</span>
              <span className="inline-flex items-center gap-1"><span className="w-3 h-3 rounded bg-amber-100 border border-amber-300" /> Pending (warning)</span>
              <span className="inline-flex items-center gap-1"><span className="w-3 h-3 rounded bg-rose-100 border border-rose-300" /> Rejected</span>
            </div>
          </div>

          <div className="grid grid-cols-7 gap-px bg-slate-200 border border-slate-200 rounded-lg overflow-hidden">
            {WEEKDAYS_SHORT.map((day, idx) => (
              <div
                key={day}
                className={`px-2 py-2 text-center text-xs font-semibold ${
                  idx === 6 ? "bg-amber-50 text-amber-900" : "bg-slate-50 text-slate-600"
                }`}
              >
                {day}
              </div>
            ))}
            {calendarCells.map((iso, i) => {
              if (!iso) return <div key={`blank-${i}`} className="bg-slate-50/70 min-h-[88px]" />;
              const items = leavesByDate.get(iso) || [];
              const isToday = iso === today;
              const isSun = i % 7 === 6;
              return (
                <div
                  key={iso}
                  className={`min-h-[88px] p-1.5 flex flex-col gap-1 ${
                    isToday ? "bg-indigo-50/40" : isSun ? "bg-amber-50/20" : "bg-white"
                  }`}
                >
                  <span className={`text-[11px] font-semibold ${isToday ? "text-indigo-900" : "text-slate-600"}`}>
                    {Number(iso.slice(8))}
                  </span>
                  <div className="space-y-1">
                    {items.slice(0, 3).map((lv) => (
                      <div
                        key={`${iso}-${lv.id}`}
                        title={`${lv.employee_name} · ${lv.leave_type} (${lv.status}): ${lv.reason || ""}`}
                        className={`rounded border px-1.5 py-0.5 text-[10px] font-medium truncate ${LEAVE_PILL_STYLE[lv.status] || ""}`}
                      >
                        {lv.employee_name.split(" ")[0]} · {lv.leave_type.slice(0, 4)}
                      </div>
                    ))}
                    {items.length > 3 && (
                      <span className="text-[10px] text-slate-500">+{items.length - 3} more</span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      )}

      {tab === "comp_offs" && (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Employee</th>
                  <th className="px-4 py-3">Earned Date</th>
                  <th className="px-4 py-3">Used Date</th>
                  <th className="px-4 py-3">Expiry</th>
                  <th className="px-4 py-3">Reason</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {compOffs.map((co) => (
                  <tr key={co.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{co.employee_name} <span className="text-xs text-slate-500">({co.employee_code})</span></td>
                    <td className="px-4 py-3 text-xs">{formatDate(co.earned_date)}</td>
                    <td className="px-4 py-3 text-xs">{formatDate(co.used_date)}</td>
                    <td className="px-4 py-3 text-xs">{formatDate(co.expiry_date)}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">{co.reason || "—"}</td>
                    <td className="px-4 py-3"><Badge variant={statusVariant(co.status)}>{co.status}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {tab === "availability" && (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Employee</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Reason</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {overrides.map((ov) => (
                  <tr key={ov.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{ov.employee_name} <span className="text-xs text-slate-500">({ov.employee_code})</span></td>
                    <td className="px-4 py-3 text-xs">{formatDate(ov.date)}</td>
                    <td className="px-4 py-3"><Badge variant={statusVariant(ov.status)}>{ov.status}</Badge></td>
                    <td className="px-4 py-3 text-xs text-slate-600">{ov.reason || "—"}</td>
                    <td className="px-4 py-3 text-right">
                      {isManager && (
                        <Button variant="ghost" size="sm" onClick={() => removeAvail.mutate(ov.id)}>
                          <Trash2 className="h-3.5 w-3.5 text-rose-600" />
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
                {overrides.length === 0 && (
                  <tr><td colSpan={5} className="px-4 py-8 text-center text-xs text-slate-500">No date-specific availability overrides configured.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Request Leave Modal */}
      <Modal open={leaveModalOpen} onClose={() => setLeaveModalOpen(false)} title="Create Leave Request" size="md">
        <div className="space-y-3.5">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Employee *</label>
            <select value={leaveForm.employee_id} onChange={(e) => setLeaveForm({ ...leaveForm, employee_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
              {employees.filter((e) => e.is_active).map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.employee_code})</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Leave Type</label>
            <select value={leaveForm.leave_type} onChange={(e) => setLeaveForm({ ...leaveForm, leave_type: e.target.value as LeaveType })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
              <option value="CASUAL">Casual Leave</option>
              <option value="SICK">Sick Leave</option>
              <option value="EMERGENCY">Emergency Leave</option>
              <option value="PLANNED">Planned Leave</option>
              <option value="COMP_OFF">Comp-Off</option>
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="block text-xs font-medium text-slate-700 mb-1">Start Date</label><input type="date" value={leaveForm.start_date} onChange={(e) => setLeaveForm({ ...leaveForm, start_date: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" /></div>
            <div><label className="block text-xs font-medium text-slate-700 mb-1">End Date</label><input type="date" value={leaveForm.end_date} onChange={(e) => setLeaveForm({ ...leaveForm, end_date: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" /></div>
          </div>
          <div><label className="block text-xs font-medium text-slate-700 mb-1">Reason</label><textarea rows={2} value={leaveForm.reason} onChange={(e) => setLeaveForm({ ...leaveForm, reason: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" /></div>
          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <Button variant="secondary" onClick={() => setLeaveModalOpen(false)}>Cancel</Button>
            <Button onClick={() => createLeave.mutate()} loading={createLeave.isPending}>Submit Request</Button>
          </div>
        </div>
      </Modal>

      {/* Grant Comp-Off Modal */}
      <Modal open={compModalOpen} onClose={() => setCompModalOpen(false)} title="Grant Comp-Off" size="md">
        <div className="space-y-3.5">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Employee *</label>
            <select value={compForm.employee_id} onChange={(e) => setCompForm({ ...compForm, employee_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
              {employees.filter((e) => e.is_active).map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.employee_code})</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="block text-xs font-medium text-slate-700 mb-1">Earned Date</label><input type="date" value={compForm.earned_date} onChange={(e) => setCompForm({ ...compForm, earned_date: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" /></div>
            <div><label className="block text-xs font-medium text-slate-700 mb-1">Expiry Date</label><input type="date" value={compForm.expiry_date} onChange={(e) => setCompForm({ ...compForm, expiry_date: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" /></div>
          </div>
          <div><label className="block text-xs font-medium text-slate-700 mb-1">Reason</label><input value={compForm.reason} onChange={(e) => setCompForm({ ...compForm, reason: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" /></div>
          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <Button variant="secondary" onClick={() => setCompModalOpen(false)}>Cancel</Button>
            <Button onClick={() => createCompOff.mutate()} loading={createCompOff.isPending}>Grant Comp-Off</Button>
          </div>
        </div>
      </Modal>

      {/* Mark Availability Modal */}
      <Modal open={availModalOpen} onClose={() => setAvailModalOpen(false)} title="Update Employee Availability" subtitle="Changes immediately trigger conflict revalidation on draft rosters" size="md">
        <div className="space-y-3.5">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Employee *</label>
            <select value={availForm.employee_id} onChange={(e) => setAvailForm({ ...availForm, employee_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
              {employees.filter((e) => e.is_active).map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.employee_code})</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="block text-xs font-medium text-slate-700 mb-1">Date *</label><input type="date" value={availForm.date} onChange={(e) => setAvailForm({ ...availForm, date: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" /></div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Status</label>
              <select value={availForm.status} onChange={(e) => setAvailForm({ ...availForm, status: e.target.value as AvailabilityStatus })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
                <option value="UNAVAILABLE">UNAVAILABLE</option>
                <option value="AVAILABLE">AVAILABLE</option>
                <option value="LIMITED">LIMITED</option>
                <option value="ON_LEAVE">ON_LEAVE</option>
              </select>
            </div>
          </div>
          <div><label className="block text-xs font-medium text-slate-700 mb-1">Reason</label><input value={availForm.reason} onChange={(e) => setAvailForm({ ...availForm, reason: e.target.value })} placeholder="Sick leave / emergency unavailability" className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" /></div>
          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <Button variant="secondary" onClick={() => setAvailModalOpen(false)}>Cancel</Button>
            <Button onClick={() => upsertAvail.mutate()} loading={upsertAvail.isPending}>Save & Revalidate</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
