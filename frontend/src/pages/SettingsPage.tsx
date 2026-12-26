import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Shield } from "lucide-react";
import { authApi, availabilityApi, operatingRulesApi } from "../api/endpoints";
import { extractErrorMessage } from "../api/client";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../contexts/ToastContext";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { Modal } from "../components/ui/Modal";
import { LoadingSpinner } from "../components/ui/StateViews";
import type { CalendarType, OperatingRule, ShiftType, WeeklyOffRule } from "../types";
import { CALENDAR_TYPE_LABELS, ROLE_LABELS, WEEKDAYS, WEEKDAYS_SHORT, formatWeekday } from "../utils/formatters";

export function SettingsPage() {
  const { user, isManager, isAdmin } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();

  const [tab, setTab] = useState<"rules" | "weekly_offs" | "profile" | "users">("rules");
  const [editingRule, setEditingRule] = useState<OperatingRule | null>(null);
  const [ruleForm, setRuleForm] = useState({
    calendar_type: "MON_SAT_NO_HOLIDAYS" as CalendarType,
    operate_on_holidays: false,
    min_staffing_default: 1,
    weekday_min_staffing: {} as Record<string, string>,
    default_shift: "GENERAL" as ShiftType,
    operating_weekdays: [0, 1, 2, 3, 4, 5] as number[],
    notes: "",
  });

  const [editingOffRule, setEditingOffRule] = useState<WeeklyOffRule | null>(null);
  const [offForm, setOffForm] = useState({
    preferred_day: 6,
    secondary_day: "" as string,
    fixed_day_off: "" as string,
    days_off_per_week: 1,
    pattern: "COVERAGE_FIRST" as "FIXED" | "ROTATING" | "COVERAGE_FIRST",
    effective_from: "",
    notes: "",
  });

  const [pwdForm, setPwdForm] = useState({ current_password: "", new_password: "" });

  const { data: rules = [], isLoading: rulesLoading } = useQuery({
    queryKey: ["operating-rules"],
    queryFn: () => operatingRulesApi.list(),
  });
  const { data: weeklyOffRules = [], isLoading: offLoading } = useQuery({
    queryKey: ["weekly-off-rules"],
    queryFn: availabilityApi.listWeeklyOffRules,
  });
  const { data: users = [] } = useQuery({
    queryKey: ["users"],
    queryFn: authApi.listUsers,
    enabled: isAdmin && tab === "users",
  });

  const saveRuleMutation = useMutation({
    mutationFn: () => {
      const overrides: Record<string, number> = {};
      Object.entries(ruleForm.weekday_min_staffing).forEach(([k, v]) => {
        const trimmed = v.trim();
        if (trimmed !== "") {
          overrides[k] = Number(trimmed);
        }
      });
      return operatingRulesApi.update(editingRule!.id, {
        calendar_type: ruleForm.calendar_type,
        operate_on_holidays: ruleForm.operate_on_holidays,
        min_staffing_default: Number(ruleForm.min_staffing_default),
        weekday_min_staffing: overrides,
        default_shift: ruleForm.default_shift,
        operating_weekdays: ruleForm.operating_weekdays,
        notes: ruleForm.notes || null,
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["operating-rules"] });
      qc.invalidateQueries({ queryKey: ["conflicts"] });
      qc.invalidateQueries({ queryKey: ["coverage-summary"] });
      qc.invalidateQueries({ queryKey: ["rosters"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      qc.invalidateQueries({ queryKey: ["dashboard-analytics"] });
      toast.success("Operating rule updated & draft rosters revalidated!");
      setEditingRule(null);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const saveOffRuleMutation = useMutation({
    mutationFn: () =>
      availabilityApi.upsertWeeklyOffRule({
        employee_id: editingOffRule!.employee_id,
        preferred_day: Number(offForm.preferred_day),
        secondary_day: offForm.secondary_day === "" ? null : Number(offForm.secondary_day),
        fixed_day_off: offForm.fixed_day_off === "" ? null : Number(offForm.fixed_day_off),
        days_off_per_week: Number(offForm.days_off_per_week),
        pattern: offForm.pattern,
        effective_from: offForm.effective_from || editingOffRule!.effective_from,
        notes: offForm.notes || null,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["weekly-off-rules"] });
      qc.invalidateQueries({ queryKey: ["employees"] });
      qc.invalidateQueries({ queryKey: ["conflicts"] });
      qc.invalidateQueries({ queryKey: ["rosters"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      toast.success("Weekly-off rule updated & draft rosters revalidated!");
      setEditingOffRule(null);
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  const pwdMutation = useMutation({
    mutationFn: () => authApi.changePassword(pwdForm.current_password, pwdForm.new_password),
    onSuccess: () => {
      toast.success("Password updated successfully");
      setPwdForm({ current_password: "", new_password: "" });
    },
    onError: (err) => toast.error(extractErrorMessage(err)),
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Settings & Operating Rules</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Configure brand-process working calendars, day-specific minimum staffing, employee weekly-off rules, and access control
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200">
        <button onClick={() => setTab("rules")} className={`px-4 py-2.5 text-sm font-medium border-b-2 ${tab === "rules" ? "border-indigo-900 text-indigo-900" : "border-transparent text-slate-500 hover:text-slate-800"}`}>
          Operating Calendars ({rules.length})
        </button>
        <button onClick={() => setTab("weekly_offs")} className={`px-4 py-2.5 text-sm font-medium border-b-2 ${tab === "weekly_offs" ? "border-indigo-900 text-indigo-900" : "border-transparent text-slate-500 hover:text-slate-800"}`}>
          Weekly-Off Rules ({weeklyOffRules.length})
        </button>
        <button onClick={() => setTab("profile")} className={`px-4 py-2.5 text-sm font-medium border-b-2 ${tab === "profile" ? "border-indigo-900 text-indigo-900" : "border-transparent text-slate-500 hover:text-slate-800"}`}>
          My Account
        </button>
        {isAdmin && (
          <button onClick={() => setTab("users")} className={`px-4 py-2.5 text-sm font-medium border-b-2 ${tab === "users" ? "border-indigo-900 text-indigo-900" : "border-transparent text-slate-500 hover:text-slate-800"}`}>
            User Accounts
          </button>
        )}
      </div>

      {tab === "rules" && (
        <Card className="overflow-hidden">
          {rulesLoading ? (
            <LoadingSpinner />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
                  <tr>
                    <th className="px-4 py-3">Brand</th>
                    <th className="px-4 py-3">Process</th>
                    <th className="px-4 py-3">Calendar Rule</th>
                    <th className="px-4 py-3">Operating Days</th>
                    <th className="px-4 py-3">Min Staffing</th>
                    <th className="px-4 py-3">Holidays</th>
                    <th className="px-4 py-3 text-right">Edit</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rules.map((r) => {
                    const customEntries = Object.entries(r.weekday_min_staffing || {}).sort(([a], [b]) => Number(a) - Number(b));
                    return (
                      <tr key={r.id} className="hover:bg-slate-50/70">
                        <td className="px-4 py-2.5 font-medium text-slate-900">{r.brand_name}</td>
                        <td className="px-4 py-2.5"><Badge variant="info">{r.process_code}</Badge></td>
                        <td className="px-4 py-2.5 text-xs text-slate-700">{CALENDAR_TYPE_LABELS[r.calendar_type]}</td>
                        <td className="px-4 py-2.5 text-xs text-slate-600">
                          {r.operating_weekdays.map((d) => WEEKDAYS_SHORT[d]).join(", ")}
                        </td>
                        <td className="px-4 py-2.5 text-xs">
                          <span className="font-medium text-slate-900">{r.min_staffing_default} default</span>
                          {customEntries.length > 0 && (
                            <p className="text-[11px] text-indigo-700 mt-0.5">
                              {customEntries.map(([k, v]) => `${WEEKDAYS_SHORT[Number(k)]}:${v}`).join(" · ")}
                            </p>
                          )}
                        </td>
                        <td className="px-4 py-2.5">
                          <Badge variant={r.operate_on_holidays ? "warning" : "teal"}>
                            {r.operate_on_holidays ? "Open" : "Closed"}
                          </Badge>
                        </td>
                        <td className="px-4 py-2.5 text-right">
                          {isManager && (
                            <Button
                              variant="ghost"
                              size="sm"
                              aria-label={`Edit rule ${r.brand_code} ${r.process_code}`}
                              onClick={() => {
                                const strOverrides: Record<string, string> = {};
                                Object.entries(r.weekday_min_staffing || {}).forEach(([k, v]) => {
                                  strOverrides[k] = String(v);
                                });
                                setEditingRule(r);
                                setRuleForm({
                                  calendar_type: r.calendar_type,
                                  operate_on_holidays: r.operate_on_holidays,
                                  min_staffing_default: r.min_staffing_default,
                                  weekday_min_staffing: strOverrides,
                                  default_shift: r.default_shift,
                                  operating_weekdays: [...r.operating_weekdays],
                                  notes: r.notes || "",
                                });
                              }}
                            >
                              <Pencil className="h-3.5 w-3.5" />
                            </Button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {tab === "weekly_offs" && (
        <Card className="overflow-hidden">
          <CardHeader
            title="Employee Weekly-Off Rules"
            subtitle="Employee working schedules are decoupled from brand operating calendars. Changes revalidate draft rosters immediately."
          />
          {offLoading ? (
            <LoadingSpinner />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
                  <tr>
                    <th className="px-4 py-3">Employee</th>
                    <th className="px-4 py-3">Pattern</th>
                    <th className="px-4 py-3">Preferred Day</th>
                    <th className="px-4 py-3">Secondary Day</th>
                    <th className="px-4 py-3">Fixed Day</th>
                    <th className="px-4 py-3">Days Off / Wk</th>
                    <th className="px-4 py-3 text-right">Edit</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {weeklyOffRules.map((wr) => (
                    <tr key={wr.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-2.5">
                        <p className="font-medium text-slate-900">{wr.employee_name}</p>
                        <p className="text-xs text-slate-500 font-mono">{wr.employee_code}</p>
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge variant={wr.pattern === "FIXED" ? "purple" : wr.pattern === "ROTATING" ? "info" : "navy"}>
                          {wr.pattern}
                        </Badge>
                      </td>
                      <td className="px-4 py-2.5 text-xs text-slate-800">{formatWeekday(wr.preferred_day)}</td>
                      <td className="px-4 py-2.5 text-xs text-slate-600">{formatWeekday(wr.secondary_day)}</td>
                      <td className="px-4 py-2.5 text-xs text-slate-600">{formatWeekday(wr.fixed_day_off)}</td>
                      <td className="px-4 py-2.5 text-xs font-medium text-slate-900">{wr.days_off_per_week} day(s)</td>
                      <td className="px-4 py-2.5 text-right">
                        {isManager && (
                          <Button
                            variant="ghost"
                            size="sm"
                            aria-label={`Edit weekly off ${wr.employee_code}`}
                            onClick={() => {
                              setEditingOffRule(wr);
                              setOffForm({
                                preferred_day: wr.preferred_day,
                                secondary_day: wr.secondary_day !== null ? String(wr.secondary_day) : "",
                                fixed_day_off: wr.fixed_day_off !== null ? String(wr.fixed_day_off) : "",
                                days_off_per_week: wr.days_off_per_week,
                                pattern: wr.pattern,
                                effective_from: wr.effective_from,
                                notes: wr.notes || "",
                              });
                            }}
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </Button>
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

      {tab === "profile" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Card className="p-5 space-y-2 text-sm">
            <h3 className="font-semibold text-slate-900">Signed-In Profile</h3>
            <p className="text-slate-700">{user?.full_name}</p>
            <p className="text-xs text-slate-500">{user?.email}</p>
            <Badge variant="navy">{user ? ROLE_LABELS[user.role] : ""}</Badge>
          </Card>
          <Card className="p-5 space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">Change Password</h3>
            <input type="password" placeholder="Current password" value={pwdForm.current_password} onChange={(e) => setPwdForm({ ...pwdForm, current_password: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            <input type="password" placeholder="New password (min 8 chars)" value={pwdForm.new_password} onChange={(e) => setPwdForm({ ...pwdForm, new_password: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            <Button size="sm" onClick={() => pwdMutation.mutate()} loading={pwdMutation.isPending}>Update Password</Button>
          </Card>
        </div>
      )}

      {tab === "users" && isAdmin && (
        <Card>
          <CardHeader title="Role-Based User Accounts" subtitle="Admin, Operations Manager, and Pod Lead access levels" />
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Email</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{u.full_name}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">{u.email}</td>
                    <td className="px-4 py-3"><Badge variant="navy"><Shield className="h-3 w-3 mr-1" />{u.role}</Badge></td>
                    <td className="px-4 py-3"><Badge variant={u.is_active ? "success" : "neutral"}>{u.is_active ? "ACTIVE" : "INACTIVE"}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Operating Rule Edit Modal (with per-weekday min staffing overrides!) */}
      <Modal
        open={Boolean(editingRule)}
        onClose={() => setEditingRule(null)}
        title={`Edit Rule: ${editingRule?.brand_name} / ${editingRule?.process_code}`}
        subtitle="Saving immediately revalidates all draft and validated rosters"
        size="lg"
      >
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Calendar Preset</label>
            <select
              value={ruleForm.calendar_type}
              onChange={(e) => {
                const ct = e.target.value as CalendarType;
                const map: Record<string, number[]> = {
                  DAYS_365: [0, 1, 2, 3, 4, 5, 6],
                  DAILY_NO_HOLIDAYS: [0, 1, 2, 3, 4, 5, 6],
                  MON_SAT_NO_HOLIDAYS: [0, 1, 2, 3, 4, 5],
                  MON_FRI_NO_HOLIDAYS: [0, 1, 2, 3, 4],
                  CUSTOM: ruleForm.operating_weekdays,
                };
                setRuleForm({
                  ...ruleForm,
                  calendar_type: ct,
                  operating_weekdays: map[ct],
                  operate_on_holidays: ct === "DAYS_365" ? true : ruleForm.operate_on_holidays,
                });
              }}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
            >
              {Object.entries(CALENDAR_TYPE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1.5">Operating Weekdays</label>
            <div className="flex flex-wrap gap-1.5">
              {WEEKDAYS_SHORT.map((day, idx) => {
                const active = ruleForm.operating_weekdays.includes(idx);
                return (
                  <button
                    key={day}
                    type="button"
                    onClick={() =>
                      setRuleForm((f) => ({
                        ...f,
                        calendar_type: "CUSTOM",
                        operating_weekdays: active
                          ? f.operating_weekdays.filter((d) => d !== idx)
                          : [...f.operating_weekdays, idx].sort(),
                      }))
                    }
                    className={`rounded-md border px-2.5 py-1 text-xs font-medium ${active ? "border-indigo-700 bg-indigo-50 text-indigo-900" : "border-slate-200 text-slate-500"}`}
                  >
                    {day}
                  </button>
                );
              })}
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Default Min Staffing</label>
              <input type="number" min={1} max={50} value={ruleForm.min_staffing_default} onChange={(e) => setRuleForm({ ...ruleForm, min_staffing_default: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Default Shift</label>
              <select value={ruleForm.default_shift} onChange={(e) => setRuleForm({ ...ruleForm, default_shift: e.target.value as ShiftType })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white">
                <option value="MORNING">MORNING</option>
                <option value="GENERAL">GENERAL</option>
                <option value="EVENING">EVENING</option>
                <option value="NIGHT">NIGHT</option>
                <option value="FLEX">FLEX</option>
              </select>
            </div>
          </div>

          {/* Per-weekday minimum staffing overrides */}
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label className="block text-xs font-medium text-slate-700">
                Day-Specific Minimum Staffing Overrides (optional)
              </label>
              <button
                type="button"
                onClick={() => setRuleForm((f) => ({ ...f, weekday_min_staffing: {} }))}
                className="text-[11px] text-indigo-700 hover:underline"
              >
                Clear overrides
              </button>
            </div>
            <div className="grid grid-cols-4 sm:grid-cols-7 gap-2">
              {WEEKDAYS_SHORT.map((day, idx) => {
                const key = String(idx);
                return (
                  <div key={day} className="space-y-1">
                    <span className="block text-[11px] text-center font-medium text-slate-600">{day}</span>
                    <input
                      type="number"
                      min={1}
                      max={50}
                      placeholder={String(ruleForm.min_staffing_default)}
                      aria-label={`Min staffing ${WEEKDAYS[idx]}`}
                      value={ruleForm.weekday_min_staffing[key] ?? ""}
                      onChange={(e) =>
                        setRuleForm((f) => ({
                          ...f,
                          weekday_min_staffing: { ...f.weekday_min_staffing, [key]: e.target.value },
                        }))
                      }
                      className="w-full rounded-lg border border-slate-300 px-2 py-1 text-xs text-center"
                    />
                  </div>
                );
              })}
            </div>
            <p className="text-[11px] text-slate-400 mt-1">Leave blank to use default minimum staffing ({ruleForm.min_staffing_default}).</p>
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input type="checkbox" checked={ruleForm.operate_on_holidays} onChange={(e) => setRuleForm({ ...ruleForm, operate_on_holidays: e.target.checked })} />
            Operate on public holidays
          </label>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Notes</label>
            <input value={ruleForm.notes} onChange={(e) => setRuleForm({ ...ruleForm, notes: e.target.value })} placeholder="Calendar policy details..." className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
          </div>
          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <Button variant="secondary" onClick={() => setEditingRule(null)}>Cancel</Button>
            <Button onClick={() => saveRuleMutation.mutate()} loading={saveRuleMutation.isPending}>Save & Revalidate</Button>
          </div>
        </div>
      </Modal>

      {/* Weekly-Off Rule Edit Modal */}
      <Modal
        open={Boolean(editingOffRule)}
        onClose={() => setEditingOffRule(null)}
        title={`Edit Weekly-Off Rule: ${editingOffRule?.employee_name}`}
        subtitle="Changes sync with the employee profile and immediately revalidate draft rosters"
        size="md"
      >
        <div className="space-y-3.5">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Pattern</label>
              <select
                value={offForm.pattern}
                onChange={(e) => setOffForm({ ...offForm, pattern: e.target.value as any })}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
              >
                <option value="COVERAGE_FIRST">COVERAGE_FIRST</option>
                <option value="FIXED">FIXED</option>
                <option value="ROTATING">ROTATING</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Days Off / Week</label>
              <input
                type="number"
                min={1}
                max={3}
                value={offForm.days_off_per_week}
                onChange={(e) => setOffForm({ ...offForm, days_off_per_week: Number(e.target.value) })}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Preferred Off</label>
              <select
                value={offForm.preferred_day}
                onChange={(e) => setOffForm({ ...offForm, preferred_day: Number(e.target.value) })}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
              >
                {WEEKDAYS.map((d, idx) => <option key={d} value={idx}>{d}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Secondary Off</label>
              <select
                value={offForm.secondary_day}
                onChange={(e) => setOffForm({ ...offForm, secondary_day: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
              >
                <option value="">None</option>
                {WEEKDAYS.map((d, idx) => <option key={d} value={idx}>{d}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Fixed Day Off</label>
              <select
                value={offForm.fixed_day_off}
                onChange={(e) => setOffForm({ ...offForm, fixed_day_off: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
              >
                <option value="">None</option>
                {WEEKDAYS.map((d, idx) => <option key={d} value={idx}>{d}</option>)}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Effective From</label>
            <input
              type="date"
              value={offForm.effective_from}
              onChange={(e) => setOffForm({ ...offForm, effective_from: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Notes</label>
            <input
              value={offForm.notes}
              onChange={(e) => setOffForm({ ...offForm, notes: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <Button variant="secondary" onClick={() => setEditingOffRule(null)}>Cancel</Button>
            <Button onClick={() => saveOffRuleMutation.mutate()} loading={saveOffRuleMutation.isPending}>Save Rule</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
