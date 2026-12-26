import { cn } from "../../utils/formatters";
import type { ReactNode } from "react";

type BadgeVariant =
  | "neutral"
  | "navy"
  | "success"
  | "warning"
  | "danger"
  | "teal"
  | "purple"
  | "info";

const variantClasses: Record<BadgeVariant, string> = {
  neutral: "bg-slate-100 text-slate-700 border-slate-200",
  navy: "bg-indigo-50 text-indigo-800 border-indigo-200",
  info: "bg-blue-50 text-blue-700 border-blue-200",
  success: "bg-emerald-50 text-emerald-700 border-emerald-200",
  warning: "bg-amber-50 text-amber-800 border-amber-200",
  danger: "bg-rose-50 text-rose-700 border-rose-200",
  teal: "bg-teal-50 text-teal-700 border-teal-200",
  purple: "bg-purple-50 text-purple-700 border-purple-200",
};

export function Badge({
  children,
  variant = "neutral",
  className,
}: {
  children: ReactNode;
  variant?: BadgeVariant;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        variantClasses[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

export function severityVariant(severity: string): BadgeVariant {
  switch (severity) {
    case "CRITICAL":
      return "danger";
    case "HIGH":
      return "warning";
    case "MEDIUM":
      return "info";
    default:
      return "neutral";
  }
}

export function statusVariant(status: string): BadgeVariant {
  switch (status) {
    case "APPROVED":
    case "PUBLISHED":
    case "VALIDATED":
    case "ACTIVE":
    case "RESOLVED":
    case "AVAILABLE":
      return "success";
    case "PENDING":
    case "DRAFT":
    case "LIMITED":
    case "ACKNOWLEDGED":
      return "warning";
    case "REJECTED":
    case "UNAVAILABLE":
    case "OPEN":
    case "ON_LEAVE":
      return "danger";
    case "USED":
    case "COMP_OFF":
      return "purple";
    case "HOLIDAY":
      return "teal";
    default:
      return "neutral";
  }
}
