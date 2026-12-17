import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import { Badge, KPI, SimBadge, Spinner, sohColor } from '../components/ui';

interface FleetRow {
  id: string; serial_number: string; manufacturer: string; model: string;
  chemistry: string; fleet_group?: string; location?: string; vehicle?: string;
  nominal_capacity_kwh: number; soh_percent?: number; confidence?: number;
  worst_open_risk: string; is_demo: boolean;
}
interface Fleet { kpis: Record<string, number | null>; batteries: FleetRow[] }

export default function Dashboard() {
  const [fleet, setFleet] = useState<Fleet | null>(null);
  const [filter, setFilter] = useState({ chemistry: '', risk: '', group: '' });
  useEffect(() => { api('/api/fleet/dashboard').then(setFleet).catch(console.error); }, []);
  if (!fleet) return <Spinner />;
  const k = fleet.kpis;
  const rows = fleet.batteries.filter(b =>
    (!filter.chemistry || b.chemistry === filter.chemistry) &&
    (!filter.risk || b.worst_open_risk === filter.risk) &&
    (!filter.group || b.fleet_group === filter.group));
  const uniq = (f: (b: FleetRow) => string | undefined) => [...new Set(fleet.batteries.map(f).filter(Boolean))] as string[];
  const sel = 'bg-midnight border border-white/10 rounded-lg px-2 py-1.5 text-xs text-muted';

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Fleet Dashboard</h1>
        <p className="text-sm text-muted">Organization-wide battery health and risk overview.</p>
      </div>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <KPI label="Batteries registered" value={k.total_batteries ?? 0} sub={`${k.actively_monitored ?? 0} actively monitored`} />
        <KPI label="Average fleet SOH" value={k.avg_fleet_soh != null ? `${k.avg_fleet_soh}%` : '—'} tone={sohColor(k.avg_fleet_soh)} />
        <KPI label="Requiring inspection" value={k.requiring_inspection ?? 0} sub={`${k.critical_risk ?? 0} critical indicators`} tone={(k.requiring_inspection ?? 0) > 0 ? 'text-warn' : 'text-healthy'} />
        <KPI label="Energy capacity" value={`${k.total_energy_capacity_kwh ?? 0} kWh`} sub={`≈${k.estimated_degraded_capacity_kwh ?? 0} kWh degraded (est.)`} />
      </div>
      <div className="card">
        <div className="flex items-center justify-between mb-4 flex-wrap gap-2">
          <h2 className="font-medium">Batteries</h2>
          <div className="flex gap-2">
            <select className={sel} value={filter.chemistry} onChange={e => setFilter({ ...filter, chemistry: e.target.value })}>
              <option value="">All chemistries</option>{uniq(b => b.chemistry).map(c => <option key={c}>{c}</option>)}
            </select>
            <select className={sel} value={filter.group} onChange={e => setFilter({ ...filter, group: e.target.value })}>
              <option value="">All groups</option>{uniq(b => b.fleet_group).map(c => <option key={c}>{c}</option>)}
            </select>
            <select className={sel} value={filter.risk} onChange={e => setFilter({ ...filter, risk: e.target.value })}>
              <option value="">All risk levels</option>
              {['critical', 'high', 'moderate', 'low', 'normal'].map(c => <option key={c}>{c}</option>)}
            </select>
          </div>
        </div>
        <table className="w-full text-sm">
          <thead><tr className="text-left text-xs text-muted uppercase tracking-wider border-b border-white/5">
            <th className="py-2">Battery</th><th>Chemistry</th><th>Group</th><th>Capacity</th><th>Est. SOH</th><th>Risk</th><th></th>
          </tr></thead>
          <tbody>
            {rows.map(b => (
              <tr key={b.id} className="border-b border-white/5 hover:bg-white/5">
                <td className="py-3">
                  <Link to={`/batteries/${b.id}`} className="font-medium hover:text-cyan-accent">{b.serial_number}</Link>
                  <div className="text-xs text-muted">{b.manufacturer} {b.model}</div>
                </td>
                <td>{b.chemistry}</td>
                <td className="text-muted">{b.fleet_group ?? '—'}</td>
                <td>{b.nominal_capacity_kwh} kWh</td>
                <td className={sohColor(b.soh_percent)}>{b.soh_percent != null ? `${b.soh_percent}%` : 'no data'}</td>
                <td><Badge tone={b.worst_open_risk}>{b.worst_open_risk}</Badge></td>
                <td><SimBadge show={b.is_demo} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
