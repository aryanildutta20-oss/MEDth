import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Calendar,
  ClipboardList,
  Activity,
  ScanLine,
  FileText,
  Clock,
  QrCode,
  AlertTriangle,
  CheckCircle2,
  ShieldCheck,
  Flag,
} from 'lucide-react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { AppShell } from '../../components/layout/AppShell';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { useApp } from '../../context/AppContext';
import { apiRequest } from '../../lib/api';

type DocTab = 'appointments' | 'checkups' | 'operations' | 'lab-viewer' | 'prescriptions' | 'follow-ups';

export function DoctorWorkspace() {
  const { toast } = useApp();
  const qc = useQueryClient();
  const [tab, setTab] = useState<DocTab>('appointments');
  const [selectedPatientId, setSelectedPatientId] = useState<string | null>(null);
  const [selectedReportId, setSelectedReportId] = useState<string | null>(null);
  const [annText, setAnnText] = useState('');
  const [annRedFlag, setAnnRedFlag] = useState(false);

  // Consultation note + Rx forms
  const [noteForm, setNoteForm] = useState({ chief_complaint: '', clinical_notes: '', follow_up_notes: '', next_follow_up_date: '', routing_destination: 'checkup' });
  const [rxForm, setRxForm] = useState({ diagnosis_summary: '', instructions: '', routed_to: 'checkup', medicine_name: '', dosage: '1 tab', frequency: 'Once daily' });
  const [aliasInput, setAliasInput] = useState('');

  const { data: profile } = useQuery({
    queryKey: ['doc-profile'],
    queryFn: () => apiRequest('/doctors/me/profile'),
  });

  const { data: appointments } = useQuery({
    queryKey: ['doc-appts'],
    queryFn: () => apiRequest('/doctors/me/appointments'),
  });

  const activePatientId = selectedPatientId || appointments?.[0]?.patient_id || null;
  const activeHospitalId = appointments?.[0]?.hospital_id || profile?.hospitals?.[0]?.id || '';

  const { data: patientSummary } = useQuery({
    queryKey: ['doc-pat-summary', activePatientId],
    queryFn: () => apiRequest(`/doctors/me/patients/${activePatientId}/summary`),
    enabled: !!activePatientId && (tab === 'checkups' || tab === 'lab-viewer'),
  });

  const { data: operations } = useQuery({
    queryKey: ['doc-ops'],
    queryFn: () => apiRequest('/doctors/me/operations'),
    enabled: tab === 'operations',
  });

  const { data: prescriptions } = useQuery({
    queryKey: ['doc-rxs'],
    queryFn: () => apiRequest('/doctors/me/prescriptions'),
    enabled: tab === 'prescriptions',
  });

  const { data: followUps } = useQuery({
    queryKey: ['doc-followups'],
    queryFn: () => apiRequest('/doctors/me/follow-ups'),
    enabled: tab === 'follow-ups',
  });

  const { data: orders } = useQuery({
    queryKey: ['diag-orders'],
    queryFn: () => apiRequest('/diagnostics/orders'),
    enabled: tab === 'lab-viewer',
  });

  const { data: reports } = useQuery({
    queryKey: ['diag-reports', activePatientId],
    queryFn: () => apiRequest(`/diagnostics/reports${activePatientId ? `?patient_id=${activePatientId}` : ''}`),
    enabled: tab === 'lab-viewer',
  });

  const { data: clinicalCtx } = useQuery({
    queryKey: ['diag-context', activePatientId],
    queryFn: () => apiRequest(`/diagnostics/patients/${activePatientId}/context`),
    enabled: !!activePatientId && tab === 'lab-viewer',
  });

  async function setPresence(status: string, method = 'alias_id') {
    try {
      await apiRequest('/doctors/me/presence', {
        method: 'POST',
        body: JSON.stringify({
          status,
          method,
          alias_id_confirm: aliasInput || undefined,
          hospital_id: activeHospitalId || undefined,
        }),
      });
      qc.invalidateQueries({ queryKey: ['doc-profile'] });
      toast(`Presence updated to ${status}`, 'success');
    } catch (err: any) {
      toast(err.message, 'error');
    }
  }

  async function updateApptStatus(id: string, status: string) {
    await apiRequest(`/doctors/me/appointments/${id}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    });
    qc.invalidateQueries({ queryKey: ['doc-appts'] });
    toast(`Appointment marked ${status}`, 'success');
  }

  async function submitNote(e: React.FormEvent) {
    e.preventDefault();
    if (!activePatientId || !activeHospitalId) return;
    await apiRequest('/doctors/me/consultations', {
      method: 'POST',
      body: JSON.stringify({ ...noteForm, patient_id: activePatientId, hospital_id: activeHospitalId }),
    });
    setNoteForm({ chief_complaint: '', clinical_notes: '', follow_up_notes: '', next_follow_up_date: '', routing_destination: 'checkup' });
    qc.invalidateQueries({ queryKey: ['doc-pat-summary', activePatientId] });
    toast('Consultation note saved & follow-up synced.', 'success');
  }

  async function submitRx(e: React.FormEvent) {
    e.preventDefault();
    if (!activePatientId || !activeHospitalId) return;
    await apiRequest('/doctors/me/prescriptions', {
      method: 'POST',
      body: JSON.stringify({
        patient_id: activePatientId,
        hospital_id: activeHospitalId,
        diagnosis_summary: rxForm.diagnosis_summary,
        instructions: rxForm.instructions,
        routed_to: rxForm.routed_to,
        items: rxForm.medicine_name
          ? [{ medicine_name: rxForm.medicine_name, dosage: rxForm.dosage, frequency: rxForm.frequency, duration_days: 30 }]
          : [],
      }),
    });
    setRxForm({ diagnosis_summary: '', instructions: '', routed_to: 'checkup', medicine_name: '', dosage: '1 tab', frequency: 'Once daily' });
    qc.invalidateQueries({ queryKey: ['doc-pat-summary', activePatientId] });
    qc.invalidateQueries({ queryKey: ['doc-rxs'] });
    toast('Prescription issued & auto-synced to patient Vault.', 'success');
  }

  async function addAnnotation(reportId: string) {
    if (!annText.trim()) return;
    await apiRequest(`/diagnostics/reports/${reportId}/annotations`, {
      method: 'POST',
      body: JSON.stringify({ observation: annText, red_flag: annRedFlag, reviewed_status: 'Reviewed' }),
    });
    setAnnText('');
    setAnnRedFlag(false);
    qc.invalidateQueries({ queryKey: ['diag-reports', activePatientId] });
    toast('Immutable annotation saved separately from original file.', 'success');
  }

  async function advanceOrder(orderId: string, new_status: string) {
    await apiRequest(`/diagnostics/orders/${orderId}/stage`, {
      method: 'PATCH',
      body: JSON.stringify({ new_status }),
    });
    qc.invalidateQueries({ queryKey: ['diag-orders'] });
    toast(`Order moved to ${new_status}`, 'success');
  }

  const activeReport = reports?.find((r: any) => r.id === selectedReportId) || reports?.[0] || null;
  const navItems = [
    { label: 'Appointments', to: '/doctor', icon: <Calendar className="w-4 h-4" /> },
    { label: 'Checkups', to: '/doctor', icon: <ClipboardList className="w-4 h-4" /> },
    { label: 'Operations', to: '/doctor', icon: <Activity className="w-4 h-4" /> },
    { label: 'Vitals & Lab Viewer', to: '/doctor', icon: <ScanLine className="w-4 h-4" /> },
    { label: 'Prescriptions', to: '/doctor', icon: <FileText className="w-4 h-4" /> },
    { label: 'Follow-ups', to: '/doctor', icon: <Clock className="w-4 h-4" /> },
  ];

  return (
    <AppShell portalTitle="Doctor Workspace" portalBadge={profile?.alias_id || 'Verified Clinician'} navItems={navItems}>
      {/* Alias ID & QR Presence Scanner Bar */}
      {profile && (
        <div className="medth-card p-4 mb-6 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-xl bg-teal-50 dark:bg-teal-950/60 border border-teal-200 dark:border-teal-800 flex items-center justify-center">
              <QrCode className="w-6 h-6 text-[#159C91]" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold text-[#17365D] dark:text-white">{profile.full_name}</h1>
                <StatusBadge status={profile.presence_status} />
                <StatusBadge status={profile.verification_status} />
              </div>
              <p className="text-xs text-slate-500">
                Alias ID: <strong className="font-mono text-[#159C91]">{profile.alias_id}</strong> · {profile.qualifications} · Reg: {profile.medical_registration_id}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              value={aliasInput}
              onChange={(e) => setAliasInput(e.target.value)}
              placeholder={`Optional confirm: ${profile.alias_id}`}
              className="medth-input w-44 py-1.5 text-xs font-mono"
            />
            {['On Duty', 'In Surgery', 'Break', 'Off Duty'].map((st) => (
              <button
                key={st}
                onClick={() => setPresence(st, aliasInput ? 'qr_scan' : 'alias_id')}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border ${
                  profile.presence_status === st
                    ? 'bg-[#159C91] text-white border-[#159C91]'
                    : 'bg-white dark:bg-slate-900 border-slate-300 dark:border-slate-700 hover:bg-slate-50'
                }`}
              >
                {st}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Workspace Tabs */}
      <div className="flex flex-wrap gap-1.5 mb-5">
        {(
          [
            ['appointments', 'A. Appointments'],
            ['checkups', 'B. Checkups'],
            ['operations', 'C. Operations'],
            ['lab-viewer', 'D. Vitals & Lab Viewer'],
            ['prescriptions', 'E. Prescriptions'],
            ['follow-ups', 'F. Follow-ups'],
          ] as [DocTab, string][]
        ).map(([id, label]) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={`px-3.5 py-2 rounded-lg text-xs font-semibold border transition-colors ${
              tab === id
                ? 'bg-[#17365D] text-white border-[#17365D] dark:bg-[#3978B8]'
                : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'appointments' && (
        <div className="medth-card overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800 text-xs text-slate-500">
              <tr>
                <th className="text-left px-4 py-3">Patient</th>
                <th className="text-left px-4 py-3">Date / Time</th>
                <th className="text-left px-4 py-3">Type</th>
                <th className="text-left px-4 py-3">Facility</th>
                <th className="text-left px-4 py-3">Status</th>
                <th className="text-left px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(appointments || []).map((a: any) => (
                <tr key={a.id}>
                  <td className="px-4 py-3">
                    <p className="font-semibold">{a.patient_name}</p>
                    <p className="text-xs text-slate-500">{a.reason}</p>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{a.appointment_date} {a.slot_time}</td>
                  <td className="px-4 py-3 text-xs capitalize">{a.appointment_type}</td>
                  <td className="px-4 py-3 text-xs">{a.hospital_name}</td>
                  <td className="px-4 py-3"><StatusBadge status={a.status} /></td>
                  <td className="px-4 py-3 flex flex-wrap gap-1.5">
                    <button
                      onClick={() => {
                        setSelectedPatientId(a.patient_id);
                        setTab('checkups');
                      }}
                      className="medth-btn-outline text-[11px] py-1 px-2"
                    >
                      Open Checkup
                    </button>
                    <button
                      onClick={() => {
                        setSelectedPatientId(a.patient_id);
                        setTab('lab-viewer');
                      }}
                      className="medth-btn-teal text-[11px] py-1 px-2"
                    >
                      Lab Viewer
                    </button>
                    {a.status !== 'Completed' && (
                      <button
                        onClick={() => updateApptStatus(a.id, 'Completed')}
                        className="medth-btn-primary text-[11px] py-1 px-2"
                      >
                        Mark Done
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'checkups' && patientSummary && (
        <div className="grid lg:grid-cols-12 gap-5">
          <div className="lg:col-span-7 space-y-5">
            <div className="medth-card p-5">
              <h2 className="text-base font-bold text-[#17365D] dark:text-white">{patientSummary.patient.full_name}</h2>
              <p className="text-xs text-slate-500">
                UID: {patientSummary.patient.medth_uid} · Age {patientSummary.patient.age} · Blood {patientSummary.patient.blood_group} · Emergency: {patientSummary.patient.emergency_contact_phone}
              </p>
              {patientSummary.missed_doses.length > 0 && (
                <div className="mt-3 p-3 rounded-lg bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-xs text-red-800 dark:text-red-200 flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-red-600" />
                  <div>
                    <strong>Adherence Alert ({patientSummary.missed_doses.length} Missed Doses):</strong>{' '}
                    {patientSummary.missed_doses.map((d: any) => `${d.medicine_name} (${d.scheduled_for.slice(0, 10)})`).join(', ')}
                  </div>
                </div>
              )}
            </div>

            <form onSubmit={submitNote} className="medth-card p-5 space-y-3">
              <h3 className="text-sm font-bold text-[#17365D] dark:text-white">Create Consultation Note</h3>
              <input placeholder="Chief complaint" className="medth-input" value={noteForm.chief_complaint} onChange={(e) => setNoteForm({ ...noteForm, chief_complaint: e.target.value })} />
              <textarea placeholder="Clinical observations & notes..." className="medth-input" rows={3} required value={noteForm.clinical_notes} onChange={(e) => setNoteForm({ ...noteForm, clinical_notes: e.target.value })} />
              <div className="grid sm:grid-cols-2 gap-3">
                <input type="date" className="medth-input" value={noteForm.next_follow_up_date} onChange={(e) => setNoteForm({ ...noteForm, next_follow_up_date: e.target.value })} />
                <select className="medth-input" value={noteForm.routing_destination} onChange={(e) => setNoteForm({ ...noteForm, routing_destination: e.target.value })}>
                  <option value="checkup">Route to Follow-up Checkup</option>
                  <option value="operation">Route to Operations</option>
                  <option value="discharged">Mark Discharged</option>
                </select>
              </div>
              <button type="submit" className="medth-btn-primary text-xs">Save Note & Schedule Follow-up</button>
            </form>

            <div className="medth-card p-5 space-y-2">
              <h3 className="text-sm font-bold">Previous Consultations</h3>
              {patientSummary.consultations.map((c: any) => (
                <div key={c.id} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 text-xs">
                  <div className="flex justify-between font-semibold">
                    <span>{c.chief_complaint || 'Clinical Review'}</span>
                    <StatusBadge status={c.routing_destination} />
                  </div>
                  <p className="text-slate-600 dark:text-slate-300 mt-1">{c.clinical_notes}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="lg:col-span-5 space-y-5">
            <form onSubmit={submitRx} className="medth-card p-5 space-y-3">
              <h3 className="text-sm font-bold text-[#17365D] dark:text-white">Issue Prescription (Auto-Syncs to Vault)</h3>
              <input placeholder="Diagnosis summary" className="medth-input" required value={rxForm.diagnosis_summary} onChange={(e) => setRxForm({ ...rxForm, diagnosis_summary: e.target.value })} />
              <input placeholder="Medicine name (e.g., Telmisartan 40mg)" className="medth-input" value={rxForm.medicine_name} onChange={(e) => setRxForm({ ...rxForm, medicine_name: e.target.value })} />
              <div className="grid grid-cols-2 gap-2">
                <input placeholder="Dosage" className="medth-input" value={rxForm.dosage} onChange={(e) => setRxForm({ ...rxForm, dosage: e.target.value })} />
                <input placeholder="Frequency" className="medth-input" value={rxForm.frequency} onChange={(e) => setRxForm({ ...rxForm, frequency: e.target.value })} />
              </div>
              <textarea placeholder="Patient instructions..." className="medth-input" rows={2} value={rxForm.instructions} onChange={(e) => setRxForm({ ...rxForm, instructions: e.target.value })} />
              <select className="medth-input" value={rxForm.routed_to} onChange={(e) => setRxForm({ ...rxForm, routed_to: e.target.value })}>
                <option value="checkup">Handoff: Checkup Queue</option>
                <option value="operations">Handoff: Operations Queue</option>
              </select>
              <button type="submit" className="medth-btn-teal w-full text-xs">Issue Versioned Prescription</button>
            </form>

            <div className="medth-card p-5">
              <h3 className="text-sm font-bold mb-2">Consented Vault Documents ({patientSummary.consented_documents.length})</h3>
              <div className="space-y-2">
                {patientSummary.consented_documents.length === 0 ? (
                  <p className="text-xs text-slate-500">No active consent granted for this patient’s vault documents.</p>
                ) : (
                  patientSummary.consented_documents.map((d: any) => (
                    <div key={d.id} className="p-2.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs flex justify-between">
                      <span className="font-medium">{d.title}</span>
                      <span className="text-[#159C91] font-mono">{d.modality}</span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {tab === 'operations' && (
        <div className="space-y-4">
          {(operations || []).map((op: any) => (
            <div key={op.id} className="medth-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold text-[#17365D] dark:text-white">{op.procedure_name}</h3>
                  <p className="text-xs text-slate-500">{op.patient_name} · {op.hospital_name} · {op.ot_room} · Op Date: {op.operation_date} · Discharge: {op.discharge_date || 'Pending'}</p>
                </div>
                <StatusBadge status={op.status} />
              </div>
              {/* Visual Follow-up Timeline with Green Ticks */}
              <div className="grid sm:grid-cols-3 gap-3">
                {op.follow_ups.map((f: any) => (
                  <div key={f.id} className={`p-3 rounded-lg border text-xs flex items-start gap-2 ${f.status === 'completed' ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800' : 'bg-slate-50 dark:bg-slate-800/60 border-slate-200 dark:border-slate-700'}`}>
                    <CheckCircle2 className={`w-4 h-4 shrink-0 mt-0.5 ${f.status === 'completed' ? 'text-emerald-600' : 'text-slate-400'}`} />
                    <div>
                      <p className="font-semibold">{f.milestone_title}</p>
                      <p className="font-mono text-[11px] text-slate-500">{f.scheduled_date}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === 'lab-viewer' && (
        <div className="space-y-6">
          {/* 7-Stage Diagnostic Order Pipeline */}
          <div className="medth-card p-5 space-y-3">
            <h2 className="text-sm font-bold text-[#17365D] dark:text-white">Diagnostic Order Pipeline (7 Stages)</h2>
            <div className="space-y-3">
              {(orders || []).map((o: any) => (
                <div key={o.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-700 flex flex-col md:flex-row md:items-center justify-between gap-2 text-xs">
                  <div>
                    <p className="font-bold">{o.test_title} <span className="text-[#159C91] font-mono">({o.modality})</span></p>
                    <p className="text-slate-500">{o.patient_name} · {o.hospital_name}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={o.status} />
                    <select
                      value={o.status}
                      onChange={(e) => advanceOrder(o.id, e.target.value)}
                      className="text-xs border rounded px-2 py-1 bg-white dark:bg-slate-900 border-slate-300 dark:border-slate-700"
                    >
                      {['Ordered', 'Scheduled', 'Sample Collected', 'Processing', 'Report Uploaded', 'Doctor Reviewed', 'Closed'].map((s) => (
                        <option key={s} value={s}>{s}</option>
                      ))}
                    </select>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Side-by-Side Viewer + Vitals & Adherence Context */}
          <div className="grid lg:grid-cols-12 gap-5">
            <div className="lg:col-span-7 medth-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-bold">Immutable Diagnostic Viewer</h2>
                <div className="flex flex-wrap gap-1.5">
                  {(reports || []).map((r: any) => (
                    <button
                      key={r.id}
                      onClick={() => setSelectedReportId(r.id)}
                      className={`px-2.5 py-1 rounded text-xs font-medium border ${activeReport?.id === r.id ? 'bg-[#17365D] text-white border-[#17365D]' : 'border-slate-300 dark:border-slate-700'}`}
                    >
                      {r.modality}: {r.report_date}
                    </button>
                  ))}
                </div>
              </div>

              {activeReport ? (
                <>
                  <div className="rounded-lg overflow-hidden border border-slate-200 dark:border-slate-700 bg-slate-950">
                    <img
                      src={activeReport.signed_preview_url}
                      alt={activeReport.title}
                      className="w-full max-h-[380px] object-contain mx-auto"
                    />
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-2">
                      <ShieldCheck className="w-4 h-4 text-[#159C91]" />
                      <span className="font-mono text-[11px]">SHA-256: {activeReport.checksum_sha256?.slice(0, 16)}... (Immutable Original)</span>
                    </div>
                    <StatusBadge status={activeReport.is_red_flagged ? 'red_flag' : activeReport.status} />
                  </div>
                  <p className="text-[11px] text-slate-500">
                    DICOM/OHIF Status: <strong>{activeReport.dicom_metadata?.ohif_status}</strong> · Study UID: <code className="font-mono">{activeReport.dicom_metadata?.study_uid_placeholder || 'N/A'}</code>
                  </p>

                  {/* Separate Versioned Clinical Annotations */}
                  <div className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-3">
                    <h3 className="text-xs font-bold">Clinical Annotations (Stored Separately from Original)</h3>
                    {activeReport.annotations.map((a: any) => (
                      <div key={a.id} className={`p-3 rounded-lg border text-xs ${a.red_flag ? 'bg-red-50 dark:bg-red-950/40 border-red-200 dark:border-red-800' : 'bg-slate-50 dark:bg-slate-800/60 border-slate-200 dark:border-slate-700'}`}>
                        <div className="flex justify-between font-semibold">
                          <span>{a.doctor_name} · v{a.version_number}</span>
                          {a.red_flag && <span className="text-red-600 inline-flex items-center gap-1"><Flag className="w-3 h-3" /> Red Flag</span>}
                        </div>
                        <p className="mt-1">{a.observation}</p>
                      </div>
                    ))}
                    <div className="flex flex-col gap-2">
                      <textarea value={annText} onChange={(e) => setAnnText(e.target.value)} placeholder="Add observation without altering raw diagnostic file..." className="medth-input text-xs" rows={2} />
                      <div className="flex items-center justify-between">
                        <label className="text-xs flex items-center gap-2 text-red-600 font-medium cursor-pointer">
                          <input type="checkbox" checked={annRedFlag} onChange={(e) => setAnnRedFlag(e.target.checked)} />
                          Mark Red-Flag Indicator
                        </label>
                        <button onClick={() => addAnnotation(activeReport.id)} className="medth-btn-primary text-xs py-1.5">
                          Save Versioned Annotation
                        </button>
                      </div>
                    </div>
                  </div>
                </>
              ) : (
                <p className="text-xs text-slate-500 py-8 text-center">No consented diagnostic reports available for this patient.</p>
              )}
            </div>

            <div className="lg:col-span-5 space-y-5">
              {/* Red Missed-Dose Adherence Overlay */}
              <div className="medth-card p-5 space-y-2">
                <h3 className="text-sm font-bold text-red-600 flex items-center gap-1.5">
                  <AlertTriangle className="w-4 h-4" /> Missed-Dose Adherence Overlay
                </h3>
                {(clinicalCtx?.missed_dose_alerts || []).length === 0 ? (
                  <p className="text-xs text-emerald-600">No missed doses logged recently.</p>
                ) : (
                  clinicalCtx.missed_dose_alerts.map((m: any) => (
                    <div key={m.id} className="p-2.5 rounded-lg bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-xs">
                      <p className="font-bold text-red-700 dark:text-red-300">{m.medicine_name} — {m.dosage}</p>
                      <p className="text-[11px] font-mono text-red-600">{m.scheduled_for.slice(0, 16).replace('T', ' ')} · {m.note || 'Missed'}</p>
                    </div>
                  ))
                )}
              </div>

              {/* Vitals Recharts Side-by-Side */}
              <div className="medth-card p-5">
                <h3 className="text-sm font-bold mb-3">Blood Pressure & Glucose Trend</h3>
                <div className="h-52 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={clinicalCtx?.vitals || []}>
                      <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                      <XAxis dataKey="recorded_date" tick={{ fontSize: 10 }} />
                      <YAxis tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Line type="monotone" dataKey="systolic_bp" stroke="#17365D" strokeWidth={2} name="Systolic BP" />
                      <Line type="monotone" dataKey="blood_glucose_mg_dl" stroke="#159C91" strokeWidth={2} name="Glucose" />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <div className="medth-card p-5">
                <h3 className="text-sm font-bold mb-3">Heart Rate & Sleep Hours</h3>
                <div className="h-44 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={clinicalCtx?.vitals || []}>
                      <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                      <XAxis dataKey="recorded_date" tick={{ fontSize: 10 }} />
                      <YAxis tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Line type="monotone" dataKey="heart_rate_bpm" stroke="#3978B8" strokeWidth={2} name="HR (bpm)" />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {tab === 'prescriptions' && (
        <div className="space-y-4">
          {(prescriptions || []).map((rx: any) => (
            <div key={rx.id} className="medth-card p-5 space-y-3">
              <div className="flex justify-between">
                <div>
                  <h3 className="text-sm font-bold">{rx.rx_reference} — {rx.patient_name}</h3>
                  <p className="text-xs text-slate-500">{rx.diagnosis_summary} · Routed to: {rx.routed_to}</p>
                </div>
                <StatusBadge status={`v${rx.current_version}`} />
              </div>
              <div className="space-y-1.5">
                {rx.versions.map((v: any) => (
                  <div key={v.version_number} className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60 text-xs">
                    <span className="font-mono font-bold text-[#159C91]">v{v.version_number}</span> · {v.change_note} — {v.instructions}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === 'follow-ups' && (
        <div className="medth-card overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800 text-xs text-slate-500">
              <tr>
                <th className="text-left px-4 py-3">Patient</th>
                <th className="text-left px-4 py-3">Milestone</th>
                <th className="text-left px-4 py-3">Scheduled Date</th>
                <th className="text-left px-4 py-3">Window</th>
                <th className="text-left px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(followUps || []).map((f: any) => (
                <tr key={f.id}>
                  <td className="px-4 py-3 font-semibold">{f.patient_name}</td>
                  <td className="px-4 py-3 text-xs">{f.milestone_title}</td>
                  <td className="px-4 py-3 font-mono text-xs">{f.scheduled_date}</td>
                  <td className="px-4 py-3 text-xs">{f.reschedule_window_days} days</td>
                  <td className="px-4 py-3"><StatusBadge status={f.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AppShell>
  );
}
