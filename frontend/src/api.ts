// BatteryDNA API client
const BASE = '';

export function token() { return localStorage.getItem('bdna_token'); }
export function setToken(t: string | null) {
  if (t) localStorage.setItem('bdna_token', t);
  else localStorage.removeItem('bdna_token');
}

export async function api(path: string, opts: RequestInit = {}) {
  const res = await fetch(`${BASE}${path}`, {
    ...opts,
    headers: {
      'Content-Type': 'application/json',
      ...(token() ? { Authorization: `Bearer ${token()}` } : {}),
      ...(opts.headers || {}),
    },
  });
  if (res.status === 401) { setToken(null); window.location.href = '/login'; throw new Error('unauthorized'); }
  if (!res.ok) throw new Error((await res.json().catch(() => ({})))?.detail || `HTTP ${res.status}`);
  return res.json();
}

export const login = (email: string, password: string) =>
  api('/api/auth/login-json', { method: 'POST', body: JSON.stringify({ email, password }) });

export const registerOrg = (body: object) =>
  api('/api/auth/register-organization', { method: 'POST', body: JSON.stringify(body) });

export interface Battery {
  id: string; serial_number: string; manufacturer: string; model: string;
  chemistry: string; nominal_capacity_kwh: number; nominal_voltage: number;
  pack_configuration?: string; vehicle_association?: string; fleet_group?: string;
  location?: string; current_owner?: string; is_demo: boolean;
  manufacturing_date?: string;
}
