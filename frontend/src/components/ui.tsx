import type { ReactNode } from 'react';

export const sevColor: Record<string, string> = {
  critical: 'text-critical', high: 'text-orange-400', moderate: 'text-warn',
  low: 'text-cyan-accent', normal: 'text-healthy',
};
export const sevBg: Record<string, string> = {
  critical: 'bg-critical/15 border-critical/40', high: 'bg-orange-400/10 border-orange-400/40',
  moderate: 'bg-warn/10 border-warn/40', low: 'bg-cyan-accent/10 border-cyan-accent/30',
  normal: 'bg-healthy/10 border-healthy/30',
};

export function sohColor(soh?: number | null) {
  if (soh == null) return 'text-muted';
  return soh >= 85 ? 'text-healthy' : soh >= 70 ? 'text-warn' : 'text-critical';
}

export function Badge({ children, tone = 'normal' }: { children: ReactNode; tone?: string }) {
  return (
    <span className={`inline-block px-2 py-0.5 rounded-md text-xs font-medium border ${sevBg[tone] ?? sevBg.normal} ${sevColor[tone] ?? ''}`}>
      {children}
    </span>
  );
}

export function KPI({ label, value, sub, tone }: { label: string; value: ReactNode; sub?: string; tone?: string }) {
  return (
    <div className="card">
      <div className="kpi-label">{label}</div>
      <div className={`kpi-value mt-1 ${tone ?? ''}`}>{value}</div>
      {sub && <div className="text-xs text-muted mt-1">{sub}</div>}
    </div>
  );
}

export function BatteryGlyph({ soh, soc }: { soh?: number | null; soc?: number | null }) {
  const level = soc ?? soh ?? 0;
  const color = (soh ?? 100) >= 85 ? '#34d399' : (soh ?? 100) >= 70 ? '#fbbf24' : '#f87171';
  return (
    <svg viewBox="0 0 120 56" className="w-28">
      <rect x="2" y="8" width="104" height="40" rx="8" fill="none" stroke="#2a3b5c" strokeWidth="3" />
      <rect x="108" y="20" width="8" height="16" rx="3" fill="#2a3b5c" />
      <rect x="7" y="13" width={94 * Math.min(level, 100) / 100} height="30" rx="5" fill={color} opacity="0.85" />
      <text x="54" y="33" textAnchor="middle" fontSize="13" fill="#0a1628" fontWeight="700">
        {level ? `${level.toFixed(0)}%` : '—'}
      </text>
    </svg>
  );
}

export function SimBadge({ show }: { show?: boolean }) {
  if (!show) return null;
  return <Badge tone="low">SIMULATED DEMO DATA</Badge>;
}

export function Spinner() {
  return <div className="flex justify-center p-10"><div className="w-8 h-8 border-2 border-cyan-accent border-t-transparent rounded-full animate-spin" /></div>;
}
