import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import {
  Area, AreaChart, CartesianGrid, Line, LineChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from 'recharts';
import { api, type Battery } from '../api';
import { Badge, BatteryGlyph, KPI, SimBadge, Spinner, sohColor } from '../components/ui';

type Tab = 'health' | 'charging' | 'risk' | 'lifecycle' | 'passport';
const tabs: { id: Tab; label: string }[] = [
  { id: 'health', label: 'Health & Degradation' },
  { id: 'charging', label: 'Charging & Usage' },
  { id: 'risk', label: 'Risk Assessment' },
  { id: 'lifecycle', label: 'RUL · Second-Life · Value' },
  { id: 'passport', label: 'Digital Passport' },
];

const tooltipStyle = { background: '#141e30', border: '1px solid #2a3b5c', borderRadius: 8, fontSize: 12 };

/* eslint-disable @typescript-eslint/no-explicit-any */
export default function BatteryDetail() {
  const { id } = useParams();
  const [battery, setBattery] = useState<Battery | null>(null);
  const [assessment, setAssessment] = useState<any>(null);
  const [measurements, setMeasurements] = useState<any[]>([]);
  const [sessions, setSessions] = useState<any[]>([]);
  const [healthHistory, setHealthHistory] = useState<any[]>([]);
  const [passport, setPassport] = useState<any>(null);
  const [warranty, setWarranty] = useState<any>(null);
  const [tab, setTab] = useState<Tab>('health');
  const [scenario, setScenario] = useState('normal');
  const [busy, setBusy] = useState(false);

  const runAssessment = useCallback(async (sc: string) => {
    setBusy(true);
    try {
      const a = await api(`/api/batteries/${id}/assess?scenario=${sc}`, { method: 'POST' });
      setAssessment(a);
      setHealthHistory(await api(`/api/batteries/${id}/health`));
      setPassport(await api(`/api/batteries/${id}/passport`));
    } finally { setBusy(false); }
  }, [id]);

  useEffect(() => {
    (async () => {
      setBattery(await api(`/api/batteries/${id}`));
      setMeasurements(await api(`/api/batteries/${id}/measurements?limit=400`));
      setSessions(await api(`/api/batteries/${id}/charging-sessions`));
      setHealthHistory(await api(`/api/batteries/${id}/health`));
      setPassport(await api(`/api/batteries/${id}/passport`));
      setWarranty(await api(`/api/batteries/${id}/warranty`));
      await runAssessment('normal');
    })().catch(console.error);
  }, [id, runAssessment]);

  if (!battery || !assessment) return <Spinner />;
  const soh = assessment.soh;
  const score = assessment.intelligence_score;
  const latestM = measurements[measurements.length - 1];

  const sohSeries = measurements.filter(m => m.bms_reported_soh != null)
    .map(m => ({ t: m.timestamp.slice(0, 10), soh: m.bms_reported_soh }));
  const tempSeries = measurements.filter(m => m.max_cell_temp_c != null)
    .map(m => ({ t: m.timestamp.slice(0, 10), temp: m.max_cell_temp_c }));
  const resistanceSeries = measurements.filter(m => m.internal_resistance_mohm != null)
    .map(m => ({ t: m.timestamp.slice(0, 10), r: m.internal_resistance_mohm }));

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between flex-wrap gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-xl font-semibold">{battery.serial_number}</h1>
            <SimBadge show={battery.is_demo} />
          </div>
          <p className="text-sm text-muted">
            {battery.manufacturer} {battery.model} · {battery.chemistry} · {battery.nominal_capacity_kwh} kWh ·
            {' '}{battery.nominal_voltage} V {battery.pack_configuration && `· ${battery.pack_configuration}`}
          </p>
          <p className="text-xs text-muted mt-1">BatteryDNA ID: <code className="text-cyan-accent">{battery.id}</code></p>
        </div>
        <div className="flex items-center gap-4">
          <BatteryGlyph soh={soh.soh_percent} soc={latestM?.soc_percent} />
          <button onClick={() => runAssessment(scenario)} disabled={busy}
            className="bg-cyan-accent text-midnight text-sm font-semibold rounded-lg px-4 py-2 hover:brightness-110 disabled:opacity-50">
            {busy ? 'Assessing…' : 'Run assessment'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        <KPI label="Estimated SOH" value={soh.soh_percent != null ? `${soh.soh_percent}%` : 'no data'} tone={sohColor(soh.soh_percent)}
          sub={soh.soh_percent != null ? `${soh.estimated_capacity_kwh} kWh of ${battery.nominal_capacity_kwh} kWh` : undefined} />
        <KPI label="Intelligence score" value={score.score} sub="not a safety rating" />
        <KPI label="Equivalent full cycles" value={soh.equivalent_full_cycles ?? '—'} />
        <KPI label="Fade rate" value={soh.degradation_rate_pct_per_month != null ? `${soh.degradation_rate_pct_per_month}%/mo` : '—'} />
        <KPI label="Data confidence" value={`${Math.round((soh.confidence ?? 0) * 100)}%`}
          sub={assessment.value_provenance === 'simulated' ? 'simulated values' : 'model-estimated'} />
      </div>

      <div className="flex gap-1 border-b border-white/10">
        {tabs.map(t => (
          <button key={t.id} onClick={() => setTab(t.id)}
            className={`px-4 py-2 text-sm rounded-t-lg ${tab === t.id ? 'bg-panel text-cyan-accent border border-b-0 border-white/10' : 'text-muted hover:text-white'}`}>
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'health' && (
        <div className="grid md:grid-cols-2 gap-4">
          <div className="card md:col-span-2">
            <h3 className="font-medium mb-1">State of Health over time</h3>
            <p className="text-xs text-muted mb-3">BMS-reported SOH ({assessment.value_provenance}); platform estimate fuses this with a chemistry-specific fade model.</p>
            <ResponsiveContainer width="100%" height={240}>
              <AreaChart data={sohSeries}>
                <CartesianGrid stroke="#1e2d4a" strokeDasharray="3 3" />
                <XAxis dataKey="t" tick={{ fill: '#8ba3c7', fontSize: 11 }} minTickGap={50} />
                <YAxis domain={[60, 100]} tick={{ fill: '#8ba3c7', fontSize: 11 }} unit="%" />
                <Tooltip contentStyle={tooltipStyle} />
                <Area dataKey="soh" stroke="#22d3ee" fill="#22d3ee22" strokeWidth={2} dot={false} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
          <div className="card">
            <h3 className="font-medium mb-3">Max cell temperature (°C)</h3>
            <ResponsiveContainer width="100%" height={180}>
              <LineChart data={tempSeries}>
                <CartesianGrid stroke="#1e2d4a" strokeDasharray="3 3" />
                <XAxis dataKey="t" tick={{ fill: '#8ba3c7', fontSize: 11 }} minTickGap={60} />
                <YAxis tick={{ fill: '#8ba3c7', fontSize: 11 }} />
                <Tooltip contentStyle={tooltipStyle} />
                <Line dataKey="temp" stroke="#fbbf24" strokeWidth={1.5} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="card">
            <h3 className="font-medium mb-3">Internal resistance (mΩ)</h3>
            <ResponsiveContainer width="100%" height={180}>
              <LineChart data={resistanceSeries}>
                <CartesianGrid stroke="#1e2d4a" strokeDasharray="3 3" />
                <XAxis dataKey="t" tick={{ fill: '#8ba3c7', fontSize: 11 }} minTickGap={60} />
                <YAxis tick={{ fill: '#8ba3c7', fontSize: 11 }} />
                <Tooltip contentStyle={tooltipStyle} />
                <Line dataKey="r" stroke="#2dd4bf" strokeWidth={1.5} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="card md:col-span-2">
            <h3 className="font-medium mb-2">Assessment methodology</h3>
            <p className="text-sm text-muted">{soh.methodology} <span className="text-cyan-accent">({soh.model_version})</span></p>
            {soh.signals && (
              <div className="flex gap-6 mt-3 text-sm">
                <div><span className="text-muted">BMS-reported SOH:</span> {soh.signals.bms_reported_soh ?? '—'}%</div>
                <div><span className="text-muted">Model estimate:</span> {soh.signals.model_estimated_soh}%</div>
                <div><span className="text-muted">Age:</span> {soh.signals.age_months} months</div>
              </div>
            )}
            <div className="mt-3 text-xs text-muted">
              Intelligence score components — {Object.entries(score.components).map(([k, v]) => `${k}: ${v}`).join(' · ')}
            </div>
          </div>
        </div>
      )}

      {tab === 'charging' && (
        <div className="grid md:grid-cols-3 gap-4">
          {[
            ['Charging sessions', assessment.usage.total_charging_sessions],
            ['Energy throughput', `${assessment.usage.total_energy_throughput_kwh} kWh`],
            ['Fast-charge share', assessment.usage.fast_charging_share != null ? `${Math.round(assessment.usage.fast_charging_share * 100)}%` : '—'],
            ['Deep discharges (<10%)', assessment.usage.deep_discharge_events],
            ['Avg operating temp', assessment.usage.avg_operating_temp_c != null ? `${assessment.usage.avg_operating_temp_c} °C` : '—'],
            ['Max recorded temp', assessment.usage.max_recorded_temp_c != null ? `${assessment.usage.max_recorded_temp_c} °C` : '—'],
          ].map(([l, v]) => <KPI key={String(l)} label={String(l)} value={v as string} />)}
          <div className="card md:col-span-3">
            <h3 className="font-medium mb-2">Behavior insights</h3>
            <ul className="list-disc list-inside text-sm text-muted space-y-1">
              {assessment.usage.insights.map((i: string) => <li key={i}>{i}</li>)}
            </ul>
          </div>
          <div className="card md:col-span-3">
            <h3 className="font-medium mb-3">Recent charging sessions</h3>
            <table className="w-full text-sm">
              <thead><tr className="text-left text-xs text-muted uppercase border-b border-white/5">
                <th className="py-2">Start</th><th>SOC</th><th>Energy</th><th>Type</th><th>Avg temp</th>
              </tr></thead>
              <tbody>{sessions.slice(-12).reverse().map((s: any) => (
                <tr key={s.id} className="border-b border-white/5">
                  <td className="py-2">{s.start_time.slice(0, 16).replace('T', ' ')}</td>
                  <td>{s.start_soc}% → {s.end_soc}%</td>
                  <td>{s.energy_kwh} kWh</td>
                  <td>{s.is_fast_charge ? <Badge tone="moderate">DC fast</Badge> : <Badge>AC</Badge>}</td>
                  <td>{s.avg_temperature_c ?? '—'} °C</td>
                </tr>))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'risk' && (
        <div className="space-y-4">
          <p className="text-xs text-muted">
            Risk findings are screening indicators from model {'risk-rules-1.0'}, not confirmed safety conditions.
            Safety decisions require validated engineering limits, BMS protections, and qualified physical inspection.
          </p>
          {assessment.risks.map((r: any, i: number) => (
            <div key={i} className="card flex gap-4 items-start">
              <Badge tone={r.severity}>{r.severity}</Badge>
              <div className="flex-1">
                <div className="font-medium">{r.title} <span className="text-xs text-muted ml-2">{r.category}</span></div>
                <p className="text-sm text-muted mt-1">{r.description}</p>
                <p className="text-sm mt-2"><span className="text-muted">Recommended:</span> {r.recommended_action}</p>
                <p className="text-xs text-muted mt-1">model confidence {Math.round((r.model_confidence ?? 0) * 100)}% · evidence: {JSON.stringify(r.supporting_evidence)}</p>
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === 'lifecycle' && (
        <div className="grid md:grid-cols-2 gap-4">
          <div className="card">
            <div className="flex items-center justify-between mb-2">
              <h3 className="font-medium">Remaining Useful Life</h3>
              <select className="bg-midnight border border-white/10 rounded-lg px-2 py-1 text-xs"
                value={scenario}
                onChange={async e => { setScenario(e.target.value); await runAssessment(e.target.value); }}>
                {['normal', 'heavy_usage', 'reduced_charging_stress', 'high_temperature'].map(s =>
                  <option key={s} value={s}>{s.replaceAll('_', ' ')}</option>)}
              </select>
            </div>
            {assessment.rul.insufficient_data ? (
              <p className="text-sm text-warn">Insufficient validated history for a lifetime prediction — BatteryDNA does not fabricate forecasts.</p>
            ) : (<>
              <div className="text-3xl font-semibold text-cyan-accent">{assessment.rul.estimated_months_remaining} <span className="text-base">months</span></div>
              <p className="text-sm text-muted mt-1">Range {assessment.rul.lower_bound_months}–{assessment.rul.upper_bound_months} months to {assessment.rul.eol_threshold_soh}% SOH · confidence {Math.round((assessment.rul.confidence ?? 0) * 100)}%</p>
            </>)}
            <ul className="list-disc list-inside text-xs text-muted mt-3 space-y-0.5">
              {assessment.rul.key_factors?.map((f: string) => <li key={f}>{f}</li>)}
            </ul>
          </div>
          <div className="card">
            <h3 className="font-medium mb-2">Second-Life Suitability</h3>
            <div className="flex items-center gap-3">
              <Badge tone={assessment.second_life.suitability === 'suitable' ? 'normal' : assessment.second_life.suitability === 'conditional' ? 'moderate' : 'critical'}>
                {assessment.second_life.suitability}
              </Badge>
              <span className="text-sm">{String(assessment.second_life.recommended_application ?? '').replaceAll('_', ' ') || '—'}</span>
            </div>
            {assessment.second_life.estimated_usable_capacity_kwh && (
              <p className="text-sm text-muted mt-2">Estimated usable capacity: {assessment.second_life.estimated_usable_capacity_kwh} kWh</p>)}
            <div className="text-xs text-muted mt-3">
              <div className="font-medium text-white/80 mb-1">Limitations</div>
              <ul className="list-disc list-inside space-y-0.5">{assessment.second_life.limitations.map((l: string) => <li key={l}>{l}</li>)}</ul>
              <div className="font-medium text-white/80 mt-2 mb-1">Required before any deployment</div>
              <ul className="list-disc list-inside space-y-0.5">{assessment.second_life.required_inspection.map((l: string) => <li key={l}>{l}</li>)}</ul>
            </div>
          </div>
          <div className="card">
            <h3 className="font-medium mb-2">Resale Valuation</h3>
            {assessment.valuation.value_low != null ? (<>
              <div className="text-2xl font-semibold">${assessment.valuation.value_low.toLocaleString()} – ${assessment.valuation.value_high.toLocaleString()}</div>
              <p className="text-sm text-muted">Condition grade {assessment.valuation.condition_grade} · confidence {Math.round((assessment.valuation.confidence ?? 0) * 100)}%</p>
              <div className="text-xs text-muted mt-2">
                {Object.entries(assessment.valuation.factors).map(([k, v]) => <div key={k}>{k}: {String(v)}</div>)}
              </div>
            </>) : <p className="text-sm text-muted">No health data — valuation unavailable.</p>}
            <p className="text-[11px] text-warn mt-3">{assessment.valuation.disclaimer}</p>
          </div>
          <div className="card">
            <h3 className="font-medium mb-2">Warranty</h3>
            {warranty && (<>
              <div className="text-sm space-y-1">
                <div><span className="text-muted">Status:</span> <Badge tone={warranty.eligibility_status === 'potentially_eligible' ? 'moderate' : 'normal'}>{warranty.eligibility_status.replaceAll('_', ' ')}</Badge></div>
                <div><span className="text-muted">Coverage:</span> {warranty.coverage ?? '—'}</div>
                <div><span className="text-muted">Period:</span> {warranty.warranty_start?.slice(0, 10)} → {warranty.warranty_end?.slice(0, 10)}</div>
                <div><span className="text-muted">Retention threshold:</span> {warranty.capacity_retention_threshold}% · current est. SOH {warranty.current_estimated_soh}%</div>
              </div>
              <p className="text-[11px] text-muted mt-3">{warranty.note}</p>
            </>)}
          </div>
        </div>
      )}

      {tab === 'passport' && passport && (
        <div className="space-y-4">
          <div className="card flex items-center justify-between flex-wrap gap-3">
            <div>
              <h3 className="font-medium">Digital Battery Passport</h3>
              <p className="text-xs text-muted mt-1">
                Hash-chained lifecycle record · chain verification:{' '}
                <span className={passport.chain_verification.valid ? 'text-healthy' : 'text-critical'}>
                  {passport.chain_verification.valid ? `VALID (${passport.chain_verification.events} events)` : 'TAMPERED'}
                </span>
              </p>
            </div>
            <div className="flex gap-2">
              <a className="text-xs bg-white/5 border border-white/10 rounded-lg px-3 py-2 hover:border-cyan-accent/50"
                href={`/api/public/passport/${battery.id}`} target="_blank" rel="noreferrer">Public verification view</a>
              <a className="text-xs bg-white/5 border border-white/10 rounded-lg px-3 py-2 hover:border-cyan-accent/50"
                href={`/api/reports/battery/${battery.id}/soh-history.csv`}>Export SOH CSV</a>
            </div>
          </div>
          <div className="card">
            <h3 className="font-medium mb-3">Lifecycle events</h3>
            <div className="space-y-3">
              {passport.events.map((e: any, i: number) => (
                <div key={i} className="flex gap-3 text-sm">
                  <div className="w-2 h-2 rounded-full bg-cyan-accent mt-1.5 shrink-0" />
                  <div>
                    <span className="font-medium">{e.type}</span>
                    <span className="text-muted ml-2">{String(e.at).slice(0, 16).replace('T', ' ')}</span>
                    <div className="text-[10px] text-muted font-mono truncate max-w-xl">{e.hash}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
          <div className="card">
            <h3 className="font-medium mb-2">Ownership history</h3>
            {passport.ownership_history?.map((o: any, i: number) => (
              <div key={i} className="text-sm text-muted">{o.owner} — {String(o.transfer_date).slice(0, 10)} {o.notes && `(${o.notes})`}</div>
            ))}
          </div>
          <div className="card">
            <h3 className="font-medium mb-2">Assessment history</h3>
            <ResponsiveContainer width="100%" height={160}>
              <LineChart data={healthHistory.map((h: any) => ({ t: h.assessed_at.slice(0, 10), soh: h.soh_percent }))}>
                <CartesianGrid stroke="#1e2d4a" strokeDasharray="3 3" />
                <XAxis dataKey="t" tick={{ fill: '#8ba3c7', fontSize: 11 }} />
                <YAxis domain={['auto', 'auto']} tick={{ fill: '#8ba3c7', fontSize: 11 }} unit="%" />
                <Tooltip contentStyle={tooltipStyle} />
                <Line dataKey="soh" stroke="#34d399" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
}
