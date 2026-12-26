import type { ReactNode } from "react";
import { cn } from "../../utils/formatters";

export function StatCard({
  label,
  value,
  sublabel,
  icon,
  tone = "default",
  onClick,
}: {
  label: string;
  value: string | number;
  sublabel?: string;
  icon?: ReactNode;
  tone?: "default" | "success" | "warning" | "danger" | "navy";
  onClick?: () => void;
}) {
  const toneRing: Record<string, string> = {
    default: "bg-slate-100 text-slate-600",
    navy: "bg-indigo-50 text-indigo-800",
    success: "bg-emerald-50 text-emerald-700",
    warning: "bg-amber-50 text-amber-700",
    danger: "bg-rose-50 text-rose-700",
  };

  return (
    <div
      onClick={onClick}
      className={cn(
        "rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition-colors",
        onClick && "cursor-pointer hover:border-indigo-300 hover:bg-slate-50/40"
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-medium text-slate-500">{label}</p>
        {icon && <div className={cn("rounded-lg p-1.5", toneRing[tone])}>{icon}</div>}
      </div>
      <div className="mt-2 flex items-baseline gap-2">
        <span className="text-2xl font-semibold tracking-tight text-slate-900">{value}</span>
      </div>
      {sublabel && <p className="mt-1 text-xs text-slate-500">{sublabel}</p>}
    </div>
  );
}
