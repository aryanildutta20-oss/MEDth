import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  LayoutDashboard,
  Building2,
  Stethoscope,
  Calendar,
  Activity,
  CreditCard,
  ArrowLeftRight,
  Users,
  Search,
  MapPin,
  FileText,
  Archive,
  ShieldCheck,
} from 'lucide-react';
import { AppShell } from '../../components/layout/AppShell';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { useApp } from '../../context/AppContext';
import { apiRequest } from '../../lib/api';

type HospTab = 'overview' | 'departments' | 'doctors' | 'appointments' | 'operations' | 'prescriptions' | 'patients' | 'billing' | 'referrals';

export function HospitalDashboard() {
  const { user, toast } = useApp();
  const qc = useQueryClient();
  const hospitalId = user?.hospital_id || '';
  const [tab, setTab] = useState<HospTab>('overview');
  const [selectedDept, setSelectedDept] = useState<string | null>(null);
  const [includeArchived, setIncludeArchived] = useState(true);
  const [searchQ, setSearchQ] = useState('');
  const [newDeptName, setNewDeptName] = useState('');
  const [newDeptDesc, setNewDeptDesc] = useState('');

  const { data: overview } = useQuery({
    queryKey: ['hosp-overview', hospitalId],
    queryFn: () => apiRequest(`/hospitals/${hospitalId}/overview`),
    enabled: !!hospitalId,
  });

  const { data: departments } = useQuery({
    queryKey: ['hosp-depts', hospitalId],
    queryFn: () => apiRequest(`/hospitals/${hospitalId}/departments`),
    enabled: !!hospitalId,
  });

  const { data: doctors } = useQuery({
    queryKey: ['hosp-docs', hospitalId, selectedDept],
    queryFn: () =>
      apiRequest(`/hospitals/${hospitalId}/doctors${selectedDept ? `?department_id=${selectedDept}` : ''}`),
    enabled: !!hospitalId,
  });

  const { data: appointments } = useQuery({
    queryKey: ['hosp-appts', hospitalId],
    queryFn: () => apiRequest(`/hospitals/${hospitalId}/appointments`),
    enabled: !!hospitalId && tab === 'appointments',
  });

  const { data: operations } = useQuery({
    queryKey: ['hosp-ops', hospitalId],
    queryFn: () => apiRequest(`/hospitals/${hospitalId}/operations`),
    enabled: !!hospitalId && tab === 'operations',
  });

  const { data: prescriptions } = useQuery({
    queryKey: ['hosp-rxs', hospitalId],
    queryFn: () => apiRequest(`/hospitals/${hospitalId}/prescriptions`),
    enabled: !!hospitalId && tab === 'prescriptions',
  });

  const { data: patients } = useQuery({
    queryKey: ['hosp-pats', hospitalId, includeArchived],
    queryFn: () => apiRequest(`/hospitals/${hospitalId}/patients?include_archived=${includeArchived}`),
    enabled: !!hospitalId && tab === 'patients',
  });

  const { data: billing } = useQuery({
    queryKey: ['hosp-billing', hospitalId],
    queryFn: () => apiRequest(`/hospitals/${hospitalId}/billing`),
    enabled: !!hospitalId && tab === 'billing',
  });

  const { data: referrals } = useQuery({
    queryKey: ['hosp-referrals', hospitalId],
    queryFn: () => apiRequest('/referrals'),
    enabled: !!hospitalId && tab === 'referrals',
  });

  const { data: searchResults } = useQuery({
    queryKey: ['hosp-search', hospitalId, searchQ],
    queryFn: () => apiRequest(`/hospitals/${hospitalId}/search?q=${encodeURIComponent(searchQ)}`),
    enabled: !!hospitalId && searchQ.trim().length >= 2,
  });

  async function addDepartment(e: React.FormEvent) {
    e.preventDefault();
    if (!newDeptName.trim()) return;
    await apiRequest(`/hospitals/${hospitalId}/departments`, {
      method: 'POST',
      body: JSON.stringify({ name: newDeptName, description: newDeptDesc }),
    });
    setNewDeptName('');
    setNewDeptDesc('');
    qc.invalidateQueries({ queryKey: ['hosp-depts', hospitalId] });
    qc.invalidateQueries({ queryKey: ['hosp-overview', hospitalId] });
    toast('Department added to tenant directory.', 'success');
  }

  async function updatePaymentStatus(paymentId: string, status: string) {
    await apiRequest(`/hospitals/${hospitalId}/billing/${paymentId}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    });
    qc.invalidateQueries({ queryKey: ['hosp-billing', hospitalId] });
    toast(`Payment updated to ${status} (simulated ledger).`, 'success');
  }

  const navItems = [
    { label: 'Overview', to: '#overview', icon: <LayoutDashboard className="w-4 h-4" /> },
    { label: 'Departments', to: '#departments', icon: <Building2 className="w-4 h-4" /> },
    { label: 'Doctors', to: '#doctors', icon: <Stethoscope className="w-4 h-4" /> },
    { label: 'Appointments', to: '#appointments', icon: <Calendar className="w-4 h-4" /> },
    { label: 'Operations', to: '#operations', icon: <Activity className="w-4 h-4" /> },
    { label: 'Prescriptions', to: '#prescriptions', icon: <FileText className="w-4 h-4" /> },
    { label: 'Patients & Archive', to: '#patients', icon: <Users className="w-4 h-4" /> },
    { label: 'Billing & Escrow', to: '#billing', icon: <CreditCard className="w-4 h-4" /> },
    { label: 'Referrals', to: '#referrals', icon: <ArrowLeftRight className="w-4 h-4" /> },
  ];

  const h = overview?.hospital;
  const m = overview?.metrics;

  return (
    <AppShell
      portalTitle={h?.name || 'Hospital Portal'}
      portalBadge={`Tenant Isolated · ${h?.code || hospitalId.slice(0, 8)}`}
      navItems={navItems.map((n) => ({ ...n, to: `/hospital` }))}
    >
      {/* Top Tab Pills & Tenant-Scoped Search */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 mb-6">
        <div className="flex flex-wrap gap-1.5">
          {(
            [
              ['overview', 'Overview'],
              ['departments', 'Departments'],
              ['doctors', 'Doctor Directory'],
              ['appointments', 'Appointments'],
              ['operations', 'Operations'],
              ['prescriptions', 'Prescriptions'],
              ['patients', 'Patients'],
              ['billing', 'Billing'],
              ['referrals', 'Referrals'],
            ] as [HospTab, string][]
          ).map(([id, label]) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                tab === id
                  ? 'bg-[#17365D] text-white border-[#17365D] dark:bg-[#3978B8]'
                  : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-50'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="relative w-full lg:w-72">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            value={searchQ}
            onChange={(e) => setSearchQ(e.target.value)}
            placeholder="Tenant-scoped search (dept / doctor / patient)"
            className="medth-input pl-9 py-1.5 text-xs"
          />
          {searchQ.trim().length >= 2 && searchResults && (
            <div className="absolute right-0 mt-1 w-full medth-card shadow-lg p-3 z-20 text-xs space-y-2">
              <p className="text-[10px] font-semibold uppercase text-[#159C91]">Scoped to this hospital only</p>
              <div>
                <span className="font-semibold">Departments:</span>{' '}
                {searchResults.departments.map((d: any) => d.name).join(', ') || 'None'}
              </div>
              <div>
                <span className="font-semibold">Doctors:</span>{' '}
                {searchResults.doctors.map((d: any) => d.full_name).join(', ') || 'None'}
              </div>
              <div>
                <span className="font-semibold">Patients:</span>{' '}
                {searchResults.patients.map((p: any) => p.full_name).join(', ') || 'None'}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Zero Cross-Leak Banner */}
      <div className="mb-5 px-4 py-2.5 rounded-lg bg-teal-50 dark:bg-teal-950/40 border border-teal-200 dark:border-teal-800 flex items-center gap-2 text-xs text-teal-900 dark:text-teal-200">
        <ShieldCheck className="w-4 h-4 text-[#159C91] shrink-0" />
        <span>
          <strong>Zero Cross-Leak Tenant Isolation Active:</strong> API RBAC + hospital_id scoping (+ PostgreSQL RLS policies) prevent reading or searching any other hospital’s operational records.
        </span>
      </div>

      {tab === 'overview' && (
        <div className="space-y-6">
          {h && (
            <div className="medth-card p-6 flex flex-col md:flex-row justify-between gap-4">
              <div className="space-y-1.5">
                <span className="text-[11px] font-mono text-[#159C91]">{h.code} · HFR: {h.hfr_id || 'Pending'}</span>
                <h1 className="text-xl font-bold text-[#17365D] dark:text-white">{h.name}</h1>
                <p className="text-sm text-slate-600 dark:text-slate-300">{h.address}, {h.city}, {h.state}</p>
                <p className="text-xs text-slate-500">Contact: {h.contact_number} · Emergency: {h.emergency_number}</p>
              </div>
              <div className="flex flex-col items-start md:items-end justify-between gap-3">
                {h.google_maps_url && (
                  <a
                    href={h.google_maps_url}
                    target="_blank"
                    rel="noreferrer"
                    className="medth-btn-outline text-xs"
                  >
                    <MapPin className="w-3.5 h-3.5 text-[#159C91]" /> Open in Google Maps
                  </a>
                )}
                <p className="text-[11px] text-slate-500 max-w-xs md:text-right">{h.upfront_payment_rules}</p>
              </div>
            </div>
          )}

          <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-4">
            {[
              ['Departments', m?.department_count ?? 0, 'text-[#17365D] dark:text-blue-300'],
              ['Affiliated Doctors', m?.doctor_count ?? 0, 'text-[#159C91]'],
              ['Total Appointments', m?.total_appointments ?? 0, 'text-[#3978B8]'],
              ['Active Operations', m?.active_operations ?? 0, 'text-amber-600'],
              ['Completed Operations', m?.completed_operations ?? 0, 'text-emerald-600'],
            ].map(([label, val, color]) => (
              <div key={String(label)} className="medth-card p-5">
                <p className="text-xs font-medium text-slate-500">{label}</p>
                <p className={`text-2xl font-extrabold mt-1 ${color}`}>{val}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'departments' && (
        <div className="space-y-6">
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {(departments || []).map((d: any) => (
              <button
                key={d.id}
                onClick={() => {
                  setSelectedDept(d.id);
                  setTab('doctors');
                }}
                className="medth-card p-5 text-left hover:border-[#3978B8] transition-colors"
              >
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-base font-bold text-[#17365D] dark:text-white">{d.name}</h3>
                  <StatusBadge status={d.availability_status} />
                </div>
                <p className="text-xs text-slate-500 mt-1.5">{d.description}</p>
                <div className="mt-4 flex items-center justify-between text-xs text-[#159C91] font-medium">
                  <span>{d.doctor_count} Doctors</span>
                  <span>{d.contact_number} · View Directory →</span>
                </div>
              </button>
            ))}
          </div>

          <form onSubmit={addDepartment} className="medth-card p-5 max-w-xl space-y-3">
            <h3 className="text-sm font-bold text-[#17365D] dark:text-white">Add Department</h3>
            <div className="grid sm:grid-cols-2 gap-3">
              <input value={newDeptName} onChange={(e) => setNewDeptName(e.target.value)} placeholder="Department name" className="medth-input" required />
              <input value={newDeptDesc} onChange={(e) => setNewDeptDesc(e.target.value)} placeholder="Short description" className="medth-input" />
            </div>
            <button type="submit" className="medth-btn-primary text-xs">Create Department</button>
          </form>
        </div>
      )}

      {tab === 'doctors' && (
        <div className="medth-card overflow-hidden">
          <div className="px-5 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
            <h2 className="text-sm font-bold">Doctor Directory {selectedDept && '(Filtered by Department)'}</h2>
            {selectedDept && (
              <button onClick={() => setSelectedDept(null)} className="text-xs text-[#3978B8] hover:underline">
                Clear Filter
              </button>
            )}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800 text-xs text-slate-500">
                <tr>
                  <th className="text-left px-4 py-3">Doctor</th>
                  <th className="text-left px-4 py-3">Reg ID / Alias</th>
                  <th className="text-left px-4 py-3">Department</th>
                  <th className="text-left px-4 py-3">Timings</th>
                  <th className="text-left px-4 py-3">Presence</th>
                  <th className="text-left px-4 py-3">Appts / Ops</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {(doctors || []).map((d: any) => (
                  <tr key={d.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-3">
                      <p className="font-semibold">{d.full_name}</p>
                      <p className="text-xs text-slate-500">{d.qualifications}</p>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs">
                      <p>{d.medical_registration_id}</p>
                      <p className="text-[#159C91]">{d.alias_id}</p>
                    </td>
                    <td className="px-4 py-3 text-xs">{d.department_name}</td>
                    <td className="px-4 py-3 text-xs">{d.chamber_timings}</td>
                    <td className="px-4 py-3"><StatusBadge status={d.presence_status} /></td>
                    <td className="px-4 py-3 text-xs font-medium">{d.appointment_count} / {d.operations_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'appointments' && (
        <div className="medth-card overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800 text-xs text-slate-500">
              <tr>
                <th className="text-left px-4 py-3">Patient</th>
                <th className="text-left px-4 py-3">Doctor</th>
                <th className="text-left px-4 py-3">Date / Slot</th>
                <th className="text-left px-4 py-3">Type</th>
                <th className="text-left px-4 py-3">Status</th>
                <th className="text-left px-4 py-3">Payment</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(appointments || []).map((a: any) => (
                <tr key={a.id}>
                  <td className="px-4 py-3">
                    <p className="font-semibold">{a.patient_name}</p>
                    <p className="text-xs font-mono text-slate-400">{a.patient_medth_uid}</p>
                  </td>
                  <td className="px-4 py-3 text-xs">{a.doctor_name}</td>
                  <td className="px-4 py-3 text-xs font-mono">{a.appointment_date} {a.slot_time}</td>
                  <td className="px-4 py-3 text-xs capitalize">{a.appointment_type}</td>
                  <td className="px-4 py-3"><StatusBadge status={a.status} /></td>
                  <td className="px-4 py-3"><StatusBadge status={a.payment_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'operations' && (
        <div className="medth-card overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800 text-xs text-slate-500">
              <tr>
                <th className="text-left px-4 py-3">Procedure</th>
                <th className="text-left px-4 py-3">Patient</th>
                <th className="text-left px-4 py-3">Doctor</th>
                <th className="text-left px-4 py-3">Op Date / Discharge</th>
                <th className="text-left px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(operations || []).map((op: any) => (
                <tr key={op.id}>
                  <td className="px-4 py-3 font-semibold">{op.procedure_name} ({op.ot_room})</td>
                  <td className="px-4 py-3 text-xs">{op.patient_name}</td>
                  <td className="px-4 py-3 text-xs">{op.doctor_name}</td>
                  <td className="px-4 py-3 text-xs font-mono">{op.operation_date} → {op.discharge_date || 'In care'}</td>
                  <td className="px-4 py-3"><StatusBadge status={op.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'prescriptions' && (
        <div className="medth-card overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800 text-xs text-slate-500">
              <tr>
                <th className="text-left px-4 py-3">Rx Reference</th>
                <th className="text-left px-4 py-3">Patient</th>
                <th className="text-left px-4 py-3">Doctor</th>
                <th className="text-left px-4 py-3">Routed To</th>
                <th className="text-left px-4 py-3">Version</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(prescriptions || []).map((rx: any) => (
                <tr key={rx.id}>
                  <td className="px-4 py-3 font-mono text-xs font-semibold">{rx.rx_reference}</td>
                  <td className="px-4 py-3 text-xs">{rx.patient_name}</td>
                  <td className="px-4 py-3 text-xs">{rx.doctor_name}</td>
                  <td className="px-4 py-3 text-xs capitalize">{rx.routed_to}</td>
                  <td className="px-4 py-3 text-xs">v{rx.current_version}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'patients' && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <p className="text-xs text-slate-500 flex items-center gap-1.5">
              <Archive className="w-4 h-4 text-[#159C91]" />
              Referred/cancelled patients leave active directory while medico-legal & billing logs remain in restricted archive.
            </p>
            <label className="text-xs flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={includeArchived} onChange={(e) => setIncludeArchived(e.target.checked)} />
              Show restricted archive
            </label>
          </div>
          <div className="medth-card overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800 text-xs text-slate-500">
                <tr>
                  <th className="text-left px-4 py-3">Patient</th>
                  <th className="text-left px-4 py-3">MEDth UID</th>
                  <th className="text-left px-4 py-3">Directory Status</th>
                  <th className="text-left px-4 py-3">Retention Until</th>
                  <th className="text-left px-4 py-3">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {(patients || []).map((p: any) => (
                  <tr key={p.directory_id}>
                    <td className="px-4 py-3 font-semibold">{p.full_name}</td>
                    <td className="px-4 py-3 font-mono text-xs">{p.medth_uid}</td>
                    <td className="px-4 py-3"><StatusBadge status={p.directory_status} /></td>
                    <td className="px-4 py-3 text-xs font-mono">{p.retention_until_year || 'Active'}</td>
                    <td className="px-4 py-3 text-xs text-slate-500 max-w-sm">{p.archival_reason || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'billing' && billing && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            {Object.entries(billing.summary).map(([k, v]: [string, any]) => (
              <div key={k} className="medth-card p-4">
                <StatusBadge status={k} />
                <p className="text-lg font-bold mt-2">₹{Number(v).toLocaleString('en-IN')}</p>
              </div>
            ))}
          </div>
          <p className="text-xs text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 rounded-lg px-3 py-2">
            {billing.mvp_notice}
          </p>
          <div className="medth-card overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800 text-xs text-slate-500">
                <tr>
                  <th className="text-left px-4 py-3">Receipt</th>
                  <th className="text-left px-4 py-3">Patient</th>
                  <th className="text-left px-4 py-3">Description</th>
                  <th className="text-left px-4 py-3">Amount</th>
                  <th className="text-left px-4 py-3">Status</th>
                  <th className="text-left px-4 py-3">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {billing.payments.map((p: any) => (
                  <tr key={p.id}>
                    <td className="px-4 py-3 font-mono text-xs">{p.receipt_number}</td>
                    <td className="px-4 py-3 text-xs">{p.patient_name}</td>
                    <td className="px-4 py-3 text-xs">{p.description} {p.is_simulated && <span className="text-[10px] text-amber-600">(SIM)</span>}</td>
                    <td className="px-4 py-3 text-xs font-semibold">₹{p.amount}</td>
                    <td className="px-4 py-3"><StatusBadge status={p.status} /></td>
                    <td className="px-4 py-3">
                      <select
                        value={p.status}
                        onChange={(e) => updatePaymentStatus(p.id, e.target.value)}
                        className="text-xs border rounded px-2 py-1 bg-white dark:bg-slate-900 border-slate-300 dark:border-slate-700"
                      >
                        {['Paid', 'Unpaid', 'Pending', 'Refund Initiated', 'Refunded'].map((st) => (
                          <option key={st} value={st}>{st}</option>
                        ))}
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'referrals' && (
        <div className="medth-card overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800 text-xs text-slate-500">
              <tr>
                <th className="text-left px-4 py-3">Patient</th>
                <th className="text-left px-4 py-3">Referring → Receiving</th>
                <th className="text-left px-4 py-3">Reason</th>
                <th className="text-left px-4 py-3">Consent</th>
                <th className="text-left px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(referrals || []).map((r: any) => (
                <tr key={r.id}>
                  <td className="px-4 py-3 font-semibold">{r.patient_name}</td>
                  <td className="px-4 py-3 text-xs">{r.referring_hospital_name} → <strong>{r.receiving_hospital_name}</strong></td>
                  <td className="px-4 py-3 text-xs">{r.reason}</td>
                  <td className="px-4 py-3"><StatusBadge status={r.consent_status} /></td>
                  <td className="px-4 py-3"><StatusBadge status={r.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AppShell>
  );
}
