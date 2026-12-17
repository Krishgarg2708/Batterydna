import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Zap } from 'lucide-react';
import { login, registerOrg, setToken } from '../api';

export default function Login() {
  const nav = useNavigate();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [form, setForm] = useState({ email: 'demo@batterydna.io', password: 'demo12345', organization_name: '', full_name: '' });
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(''); setBusy(true);
    try {
      const r = mode === 'login'
        ? await login(form.email, form.password)
        : await registerOrg(form);
      setToken(r.access_token);
      nav('/');
    } catch (e: unknown) { setErr(e instanceof Error ? e.message : 'Failed'); }
    finally { setBusy(false); }
  };

  const input = 'w-full bg-midnight border border-white/10 rounded-lg px-3 py-2.5 text-sm focus:border-cyan-accent/60 focus:outline-none';
  return (
    <div className="min-h-screen flex items-center justify-center p-6"
      style={{ background: 'radial-gradient(900px 500px at 70% -10%, #103049 0%, #0a1628 55%)' }}>
      <div className="w-full max-w-sm">
        <div className="flex items-center gap-2 justify-center mb-2">
          <Zap className="text-cyan-accent" size={26} />
          <span className="text-2xl font-bold tracking-tight">BatteryDNA</span>
        </div>
        <p className="text-center text-muted text-sm mb-8">Every Battery Has a Story. Know Its Future.</p>
        <form onSubmit={submit} className="card space-y-3">
          {mode === 'register' && (<>
            <input className={input} placeholder="Organization name" value={form.organization_name}
              onChange={e => setForm({ ...form, organization_name: e.target.value })} required />
            <input className={input} placeholder="Full name" value={form.full_name}
              onChange={e => setForm({ ...form, full_name: e.target.value })} required />
          </>)}
          <input className={input} type="email" placeholder="Email" value={form.email}
            onChange={e => setForm({ ...form, email: e.target.value })} required />
          <input className={input} type="password" placeholder="Password" value={form.password}
            onChange={e => setForm({ ...form, password: e.target.value })} required />
          {err && <div className="text-critical text-sm">{err}</div>}
          <button disabled={busy}
            className="w-full bg-cyan-accent text-midnight font-semibold rounded-lg py-2.5 hover:brightness-110 transition disabled:opacity-50">
            {busy ? '…' : mode === 'login' ? 'Sign in' : 'Create organization'}
          </button>
          <button type="button" onClick={() => setMode(mode === 'login' ? 'register' : 'login')}
            className="w-full text-xs text-muted hover:text-white">
            {mode === 'login' ? 'New organization? Register' : 'Have an account? Sign in'}
          </button>
          <p className="text-[11px] text-muted text-center pt-1">
            Demo environment: demo@batterydna.io / demo12345 (simulated batteries)
          </p>
        </form>
      </div>
    </div>
  );
}
