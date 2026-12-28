import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ShieldAlert, Server, FileCheck, Users, Building2, Activity } from 'lucide-react';
import { AppShell } from '../../components/layout/AppShell';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { useApp } from '../../context/AppContext';
import { apiRequest } from '../../lib/api';

export function AdminOpsPortal() {
  const { user, toast } = useApp();
  const qc = useQueryClient();

  const { data: overview } = useQuery({ queryKey: ['ops-overview'], queryFn: () => apiRequest('/ops/admin/overview') });
  const { data: doctors } = useQuery({
    queryKey: ['ops-doctors'],
    queryFn: () => apiRequest('/ops/admin/doctors'),
    enabled: user?.role === 'platform_admin',
  });
  const { data: audits } = useQuery({ queryKey: ['ops-audits'], queryFn: () => apiRequest('/ops/admin/audit-logs') });
  const { data: policies } = useQuery({ queryKey: ['ops-policies'], queryFn: () => apiRequest('/ops/admin/retention-policies') });
  const { data: abdm } = useQuery({ queryKey: ['abdm-status'], queryFn: () => apiRequest('/abdm/status') });

  async function verifyDoctor(id: string, status: string) {
    await apiRequest(`/ops/admin/doctors/${id}/verify`, { method: 'PATCH', body: JSON.stringify({ status }) });
    qc.invalidateQueries({ queryKey: ['ops-doctors'] });
    toast(`Doctor verification set to ${status}.`, 'success');
  }

  const navItems = [
    { label: 'Ops Overview', to: '/ops/admin', icon: <Activity className="w-4 h-4" /> },
    { label: 'Public Landing', to: '/', icon: <Building2 className="w-4 h-4" /> },
  ];

  return (
    <AppShell portalTitle="MEDth Admin & Developer Ops" portalBadge={`Private Surface · ${user?.role}`} navItems={navItems}>
      <div className="mb-5 p-4 rounded-xl bg-amber-50 dark:bg-amber-950/50 border border-amber-300 dark:border-amber-700 flex items-start gap-2.5 text-xs text-amber-900 dark:text-amber-100">
        <ShieldAlert className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
        <span>{overview?.surface_warning || 'Isolated administrative surface — excluded from public navigation.'}</span>
      </div>

      {overview && (
        <div className="grid sm:grid-cols-3 lg:grid-cols-6 gap-3 mb-6">
          {Object.entries(overview.counts).map(([k, v]: [string, any]) => (
            <div key={k} className="medth-card p-4">
              <p className="text-[11px] uppercase text-slate-500">{k.replace('_', ' ')}</p>
              <p className="text-xl font-extrabold text-[#17365D] dark:text-white mt-1">{v}</p>
            </div>
          ))}
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 space-y-5">
          {user?.role === 'platform_admin' && doctors && (
            <div className="medth-card p-5 space-y-3">
              <h2 className="text-sm font-bold flex items-center gap-2"><Users className="w-4 h-4 text-[#159C91]" /> Doctor Verification Queue</h2>
              {doctors.map((d: any) => (
                <div key={d.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-700 flex items-center justify-between text-xs">
                  <div>
                    <p className="font-bold">{d.full_name} <span className="font-mono text-[#159C91]">{d.alias_id}</span></p>
                    <p className="text-slate-500">{d.qualifications} · Reg: {d.medical_registration_id}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={d.verification_status} />
                    {d.verification_status !== 'verified' && (
                      <button onClick={() => verifyDoctor(d.id, 'verified')} className="medth-btn-teal text-[11px] py-1 px-2">Verify</button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="medth-card p-5 space-y-3">
            <h2 className="text-sm font-bold flex items-center gap-2"><FileCheck className="w-4 h-4 text-[#3978B8]" /> Append-Only Audit Logs</h2>
            <div className="max-h-72 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800 text-xs">
              {(audits || []).map((a: any) => (
                <div key={a.id} className="py-2 flex justify-between gap-2">
                  <div>
                    <span className="font-mono font-bold text-[#17365D] dark:text-blue-300">{a.action}</span>{' '}
                    <span className="text-slate-500">({a.actor_role || 'system'}) · {a.entity_type}</span>
                  </div>
                  <span className="font-mono text-[10px] text-slate-400">{a.created_at.slice(0, 19).replace('T', ' ')}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="lg:col-span-5 space-y-5">
          <div className="medth-card p-5 space-y-2 text-xs">
            <h3 className="text-sm font-bold flex items-center gap-2"><Server className="w-4 h-4 text-[#159C91]" /> Infrastructure & Security Readiness</h3>
            {overview?.infrastructure && Object.entries(overview.infrastructure).map(([k, v]: [string, any]) => (
              <div key={k} className="flex justify-between py-1 border-b border-slate-100 dark:border-slate-800">
                <span className="text-slate-500">{k}</span>
                <span className="font-mono font-semibold">{String(v)}</span>
              </div>
            ))}
          </div>

          {abdm && (
            <div className="medth-card p-5 space-y-2 text-xs">
              <h3 className="text-sm font-bold">ABDM HIE-CM v3 Roadmap</h3>
              <p className="text-amber-600 font-semibold">{abdm.certification_status}</p>
              <p className="text-slate-500">{abdm.vault_independence}</p>
            </div>
          )}

          <div className="medth-card p-5 space-y-2 text-xs">
            <h3 className="text-sm font-bold">Record Retention Policies</h3>
            {(policies || []).map((p: any) => (
              <div key={p.id} className="p-2 rounded bg-slate-50 dark:bg-slate-800/60">
                <p className="font-semibold">{p.record_category} — {p.retention_years} yrs</p>
                <p className="text-[11px] text-slate-500">{p.legal_basis}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
