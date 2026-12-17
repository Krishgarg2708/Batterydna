import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, type Battery } from '../api';
import { SimBadge, Spinner } from '../components/ui';

export default function Registry() {
  const [batteries, setBatteries] = useState<Battery[] | null>(null);
  useEffect(() => { api('/api/batteries').then(setBatteries).catch(console.error); }, []);
  if (!batteries) return <Spinner />;
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">Battery Registry</h1>
          <p className="text-sm text-muted">Every registered battery has a unique BatteryDNA identity.</p>
        </div>
        <Link to="/register" className="bg-cyan-accent text-midnight text-sm font-semibold rounded-lg px-4 py-2 hover:brightness-110">
          Register battery
        </Link>
      </div>
      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
        {batteries.map(b => (
          <Link key={b.id} to={`/batteries/${b.id}`} className="card hover:border-cyan-accent/40 transition">
            <div className="flex justify-between items-start">
              <div className="font-medium">{b.serial_number}</div>
              <SimBadge show={b.is_demo} />
            </div>
            <div className="text-sm text-muted mt-1">{b.manufacturer} {b.model}</div>
            <div className="flex gap-4 mt-3 text-xs text-muted">
              <span>{b.chemistry}</span>
              <span>{b.nominal_capacity_kwh} kWh</span>
              <span>{b.nominal_voltage} V</span>
              {b.pack_configuration && <span>{b.pack_configuration}</span>}
            </div>
            {b.vehicle_association && <div className="text-xs text-muted mt-2">↳ {b.vehicle_association} {b.location && `· ${b.location}`}</div>}
          </Link>
        ))}
        {batteries.length === 0 && <p className="text-muted text-sm">No batteries yet — register the first one.</p>}
      </div>
    </div>
  );
}
