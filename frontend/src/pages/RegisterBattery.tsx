import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api';

const CHEMISTRIES = ['LFP', 'NMC', 'NCA', 'LI_ION', 'LEAD_ACID', 'OTHER'];

export default function RegisterBattery() {
  const nav = useNavigate();
  const [err, setErr] = useState('');
  const [f, setF] = useState({
    serial_number: '', manufacturer: '', model: '', chemistry: 'LFP',
    nominal_capacity_kwh: '', nominal_voltage: '', cell_count: '',
    pack_configuration: '', vehicle_association: '', fleet_group: '',
    location: '', current_owner: '', manufacturing_date: '',
  });
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setF({ ...f, [k]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setErr('');
    try {
      const body: Record<string, unknown> = {
        ...f,
        nominal_capacity_kwh: parseFloat(f.nominal_capacity_kwh),
        nominal_voltage: parseFloat(f.nominal_voltage),
        cell_count: f.cell_count ? parseInt(f.cell_count) : null,
        manufacturing_date: f.manufacturing_date || null,
      };
      Object.keys(body).forEach(k => { if (body[k] === '') body[k] = null; });
      const b = await api('/api/batteries', { method: 'POST', body: JSON.stringify(body) });
      nav(`/batteries/${b.id}`);
    } catch (e: unknown) { setErr(e instanceof Error ? e.message : 'Failed'); }
  };

  const input = 'w-full bg-midnight border border-white/10 rounded-lg px-3 py-2 text-sm focus:border-cyan-accent/60 focus:outline-none';
  const field = (label: string, el: React.ReactNode) => (
    <label className="block text-sm"><span className="text-xs text-muted">{label}</span>{el}</label>);

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Register Battery</h1>
        <p className="text-sm text-muted">Creates a digital identity and opens the battery's passport record.</p>
      </div>
      <form onSubmit={submit} className="card grid md:grid-cols-2 gap-4">
        {field('Serial number *', <input className={input} value={f.serial_number} onChange={set('serial_number')} required />)}
        {field('Manufacturer *', <input className={input} value={f.manufacturer} onChange={set('manufacturer')} required />)}
        {field('Model *', <input className={input} value={f.model} onChange={set('model')} required />)}
        {field('Chemistry *', <select className={input} value={f.chemistry} onChange={set('chemistry')}>{CHEMISTRIES.map(c => <option key={c}>{c}</option>)}</select>)}
        {field('Nominal capacity (kWh) *', <input className={input} type="number" step="0.1" value={f.nominal_capacity_kwh} onChange={set('nominal_capacity_kwh')} required />)}
        {field('Nominal voltage (V) *', <input className={input} type="number" step="0.1" value={f.nominal_voltage} onChange={set('nominal_voltage')} required />)}
        {field('Cell count', <input className={input} type="number" value={f.cell_count} onChange={set('cell_count')} />)}
        {field('Pack configuration', <input className={input} placeholder="96S4P" value={f.pack_configuration} onChange={set('pack_configuration')} />)}
        {field('Manufacturing date', <input className={input} type="date" value={f.manufacturing_date} onChange={set('manufacturing_date')} />)}
        {field('Vehicle / equipment', <input className={input} value={f.vehicle_association} onChange={set('vehicle_association')} />)}
        {field('Fleet group', <input className={input} value={f.fleet_group} onChange={set('fleet_group')} />)}
        {field('Location', <input className={input} value={f.location} onChange={set('location')} />)}
        {field('Current owner', <input className={input} value={f.current_owner} onChange={set('current_owner')} />)}
        {err && <div className="text-critical text-sm md:col-span-2">{err}</div>}
        <button className="md:col-span-2 bg-cyan-accent text-midnight font-semibold rounded-lg py-2.5 hover:brightness-110">
          Create BatteryDNA identity
        </button>
      </form>
    </div>
  );
}
