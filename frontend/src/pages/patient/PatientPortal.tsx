import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  FolderLock,
  ShieldCheck,
  Calendar,
  History,
  Pill,
  Activity,
  FileText,
  UserRound,
  Upload,
  AlertTriangle,
  Video,
  Send,
  ShoppingBag,
  CheckCircle2,
  XCircle,
} from 'lucide-react';
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';
import { AppShell } from '../../components/layout/AppShell';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { useApp } from '../../context/AppContext';
import { apiRequest } from '../../lib/api';

export function PatientPortal({ defaultSection = 'vault' }: { defaultSection?: string }) {
  const { user, toast } = useApp();
  const qc = useQueryClient();
  const [section, setSection] = useState(defaultSection);
  const [categoryFilter, setCategoryFilter] = useState('');
  const [previewDoc, setPreviewDoc] = useState<any>(null);

  // Upload Vault doc state
  const [uploadTitle, setUploadTitle] = useState('');
  const [uploadCategory, setUploadCategory] = useState('lab_report');
  const [uploadModality, setUploadModality] = useState('PDF');
  const [uploadFacility, setUploadFacility] = useState('Self Uploaded');
  const [uploadDate, setUploadDate] = useState(new Date().toISOString().slice(0, 10));
  const [uploadFile, setUploadFile] = useState<File | null>(null);

  // Consent grant state
  const [consentHospId, setConsentHospId] = useState('');
  const [consentPurpose, setConsentPurpose] = useState('Clinical consultation & record review');
  const [consentDays, setConsentDays] = useState(30);
  const [consentDocIds, setConsentDocIds] = useState<string[]>([]);

  // Appointment booking state
  const [bookHospId, setBookHospId] = useState('');
  const [bookDocId, setBookDocId] = useState('');
  const [bookDate, setBookDate] = useState(new Date().toISOString().slice(0, 10));
  const [bookSlot, setBookSlot] = useState('10:00');
  const [bookType, setBookType] = useState<'online' | 'offline'>('online');
  const [bookReason, setBookReason] = useState('');
  const [activeRoomApptId, setActiveRoomApptId] = useState<string | null>(null);
  const [chatText, setChatText] = useState('');

  // Vitals form
  const [vitalForm, setVitalForm] = useState({ recorded_date: new Date().toISOString().slice(0, 10), systolic_bp: '122', diastolic_bp: '80', blood_glucose_mg_dl: '108', heart_rate_bpm: '72', sleep_hours: '7.5', activity_steps: '7200' });

  const { data: profile } = useQuery({ queryKey: ['pat-profile'], queryFn: () => apiRequest('/patients/me/profile') });
  const { data: vaultDocs } = useQuery({ queryKey: ['vault-docs', categoryFilter], queryFn: () => apiRequest(`/vault/documents${categoryFilter ? `?category=${categoryFilter}` : ''}`) });
  const { data: consents } = useQuery({ queryKey: ['my-consents'], queryFn: () => apiRequest('/consent/my-consents') });
  const { data: accessHistory } = useQuery({ queryKey: ['consent-history'], queryFn: () => apiRequest('/consent/access-history') });
  const { data: referrals } = useQuery({ queryKey: ['pat-referrals'], queryFn: () => apiRequest('/referrals') });
  const { data: hospitals } = useQuery({ queryKey: ['public-hospitals'], queryFn: () => apiRequest('/hospitals/public') });
  const { data: hospDoctors } = useQuery({
    queryKey: ['pub-hosp-docs', bookHospId],
    queryFn: () => apiRequest(`/hospitals/public/${bookHospId}/doctors`),
    enabled: !!bookHospId,
  });
  const { data: myAppts } = useQuery({ queryKey: ['my-appts'], queryFn: () => apiRequest('/appointments/my') });
  const { data: roomData, refetch: refetchRoom } = useQuery({
    queryKey: ['consult-room', activeRoomApptId],
    queryFn: () => apiRequest(`/appointments/${activeRoomApptId}/consultation-room`),
    enabled: !!activeRoomApptId,
  });
  const { data: timeline } = useQuery({ queryKey: ['pat-timeline'], queryFn: () => apiRequest('/patients/me/timeline') });
  const { data: meds } = useQuery({ queryKey: ['my-meds'], queryFn: () => apiRequest('/medications/my') });
  const { data: alerts24h } = useQuery({ queryKey: ['med-alerts-24h'], queryFn: () => apiRequest('/medications/alerts/24h') });
  const { data: followUps } = useQuery({ queryKey: ['pat-followups'], queryFn: () => apiRequest('/medications/follow-ups/my') });
  const { data: vitals } = useQuery({ queryKey: ['pat-vitals'], queryFn: () => apiRequest('/patients/me/vitals') });
  const { data: myRxs } = useQuery({ queryKey: ['pat-rxs'], queryFn: () => apiRequest('/patients/me/prescriptions') });

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!uploadFile) { toast('Please select a file to upload.', 'error'); return; }
    const fd = new FormData();
    fd.append('title', uploadTitle);
    fd.append('category', uploadCategory);
    fd.append('modality', uploadModality);
    fd.append('facility_name', uploadFacility);
    fd.append('document_date', uploadDate);
    fd.append('file', uploadFile);
    await apiRequest('/vault/documents', { method: 'POST', body: fd });
    setUploadTitle('');
    setUploadFile(null);
    qc.invalidateQueries({ queryKey: ['vault-docs'] });
    toast('Encrypted record added to your Health Vault.', 'success');
  }

  async function handleGrantConsent(e: React.FormEvent) {
    e.preventDefault();
    await apiRequest('/consent/grant', {
      method: 'POST',
      body: JSON.stringify({
        grantee_hospital_id: consentHospId,
        document_ids: consentDocIds,
        purpose: consentPurpose,
        duration_days: Number(consentDays),
      }),
    });
    setConsentDocIds([]);
    qc.invalidateQueries({ queryKey: ['my-consents'] });
    qc.invalidateQueries({ queryKey: ['consent-history'] });
    toast('Consent granted & logged immutably.', 'success');
  }

  async function revokeConsent(id: string) {
    await apiRequest(`/consent/${id}/revoke`, { method: 'POST', body: JSON.stringify({ reason: 'Revoked by patient' }) });
    qc.invalidateQueries({ queryKey: ['my-consents'] });
    qc.invalidateQueries({ queryKey: ['consent-history'] });
    toast('Access revoked. Future requests will be blocked.', 'info');
  }

  async function decideReferral(id: string, approve: boolean, docIds: string[]) {
    const res = await apiRequest(`/referrals/${id}/patient-consent`, {
      method: 'POST',
      body: JSON.stringify({ approve, selected_document_ids: docIds, duration_days: 30 }),
    });
    qc.invalidateQueries({ queryKey: ['pat-referrals'] });
    qc.invalidateQueries({ queryKey: ['my-consents'] });
    toast(res.retention_notice || `Referral ${approve ? 'authorized' : 'declined'}.`, 'success');
  }

  async function bookAppointment(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest('/appointments/book', {
        method: 'POST',
        body: JSON.stringify({
          hospital_id: bookHospId,
          doctor_id: bookDocId,
          appointment_date: bookDate,
          slot_time: bookSlot,
          appointment_type: bookType,
          reason: bookReason,
          payment_method: 'ONLINE',
        }),
      });
      qc.invalidateQueries({ queryKey: ['my-appts'] });
      toast('Appointment booked (simulated escrow payment).', 'success');
    } catch (err: any) {
      toast(err.message, 'error');
    }
  }

  async function logDose(medId: string, status: 'Taken' | 'Missed' | 'Skipped') {
    await apiRequest(`/medications/${medId}/log-dose`, {
      method: 'POST',
      body: JSON.stringify({ status }),
    });
    qc.invalidateQueries({ queryKey: ['my-meds'] });
    toast(`Dose logged as ${status}`, status === 'Missed' ? 'error' : 'success');
  }

  async function markReceived(medId: string) {
    await apiRequest(`/medications/${medId}/mark-received`, { method: 'POST' });
    qc.invalidateQueries({ queryKey: ['my-meds'] });
    qc.invalidateQueries({ queryKey: ['med-alerts-24h'] });
    toast('Medicine marked received — adherence reminders active.', 'success');
  }

  async function logVital(e: React.FormEvent) {
    e.preventDefault();
    await apiRequest('/patients/me/vitals', {
      method: 'POST',
      body: JSON.stringify({
        recorded_date: vitalForm.recorded_date,
        systolic_bp: Number(vitalForm.systolic_bp),
        diastolic_bp: Number(vitalForm.diastolic_bp),
        blood_glucose_mg_dl: Number(vitalForm.blood_glucose_mg_dl),
        heart_rate_bpm: Number(vitalForm.heart_rate_bpm),
        sleep_hours: Number(vitalForm.sleep_hours),
        activity_steps: Number(vitalForm.activity_steps),
      }),
    });
    qc.invalidateQueries({ queryKey: ['pat-vitals'] });
    toast('Vital reading recorded.', 'success');
  }

  async function sendChat(e: React.FormEvent) {
    e.preventDefault();
    if (!chatText.trim() || !activeRoomApptId) return;
    await apiRequest(`/appointments/${activeRoomApptId}/chat`, {
      method: 'POST',
      body: JSON.stringify({ text: chatText }),
    });
    setChatText('');
    refetchRoom();
  }

  const navItems = [
    { label: 'Health Vault', to: '/patient/vault', icon: <FolderLock className="w-4 h-4" /> },
    { label: 'Consent & Referrals', to: '/patient/consent', icon: <ShieldCheck className="w-4 h-4" /> },
    { label: 'Appointments', to: '/patient/appointments', icon: <Calendar className="w-4 h-4" /> },
    { label: 'Health Timeline', to: '/patient/timeline', icon: <History className="w-4 h-4" /> },
    { label: 'Medication Adherence', to: '/patient/medications', icon: <Pill className="w-4 h-4" /> },
    { label: 'Prescriptions', to: '/patient/prescriptions', icon: <FileText className="w-4 h-4" /> },
    { label: 'Vitals & Trends', to: '/patient', icon: <Activity className="w-4 h-4" /> },
    { label: 'My Store', to: '/pharmacy', icon: <ShoppingBag className="w-4 h-4" /> },
  ];

  return (
    <AppShell portalTitle="Patient Portal & Health Vault" portalBadge={user?.medth_uid || 'Custodian Owned'} navItems={navItems}>
      {/* 24-Hour Unreceived Medicine Alert Banner (Blueprint Slide 6 & 8) */}
      {(alerts24h || []).length > 0 && (
        <div className="mb-5 p-4 rounded-xl bg-amber-50 dark:bg-amber-950/50 border border-amber-300 dark:border-amber-700 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-2.5 text-xs text-amber-900 dark:text-amber-100">
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold">24-Hour Unreceived Medicine Reminder</p>
              <p>{alerts24h[0].message}</p>
            </div>
          </div>
          <Link to="/pharmacy" className="medth-btn-teal text-xs shrink-0">
            <ShoppingBag className="w-3.5 h-3.5" /> Open My Store
          </Link>
        </div>
      )}

      {/* Section Tabs */}
      <div className="flex flex-wrap gap-1.5 mb-6">
        {[
          ['vault', 'Health Vault'],
          ['consent', 'Consent & Referrals'],
          ['appointments', 'Appointments & Video'],
          ['timeline', 'Health Timeline'],
          ['medications', 'Medication Adherence'],
          ['prescriptions', 'Prescriptions'],
          ['vitals', 'Vitals'],
          ['profile', 'Profile'],
        ].map(([id, label]) => (
          <button
            key={id}
            onClick={() => setSection(id)}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${
              section === id ? 'bg-[#17365D] text-white border-[#17365D] dark:bg-[#3978B8]' : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* HEALTH VAULT */}
      {section === 'vault' && (
        <div className="grid lg:grid-cols-12 gap-5">
          <div className="lg:col-span-8 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h1 className="text-lg font-bold text-[#17365D] dark:text-white">Central Patient Health Vault</h1>
              <select value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)} className="medth-input w-44 py-1 text-xs">
                <option value="">All Categories</option>
                <option value="mri">MRI</option>
                <option value="ct_scan">CT Scan</option>
                <option value="blood_report">Blood Report</option>
                <option value="lab_report">Lab Report</option>
                <option value="xray">X-Ray</option>
                <option value="ultrasound">Ultrasound</option>
                <option value="prescription">Prescriptions</option>
                <option value="vaccination">Vaccination</option>
              </select>
            </div>
            <div className="grid sm:grid-cols-2 gap-4">
              {(vaultDocs || []).map((d: any) => (
                <div key={d.id} className="medth-card p-4 flex flex-col justify-between gap-3">
                  <div>
                    <div className="flex justify-between items-start gap-2">
                      <span className="text-[11px] font-mono uppercase text-[#159C91] font-bold">{d.modality}</span>
                      <StatusBadge status={d.document_status} />
                    </div>
                    <h3 className="text-sm font-bold text-[#17365D] dark:text-white mt-1">{d.title}</h3>
                    <p className="text-xs text-slate-500 mt-0.5">{d.facility_name} · {d.document_date}</p>
                  </div>
                  <div className="flex gap-2">
                    <button onClick={() => setPreviewDoc(d)} className="medth-btn-primary text-xs py-1.5 flex-1">Preview</button>
                    <a href={d.signed_preview_url} download className="medth-btn-outline text-xs py-1.5">Signed Download</a>
                  </div>
                </div>
              ))}
            </div>
            {previewDoc && (
              <div className="medth-card p-4 space-y-2">
                <div className="flex justify-between items-center">
                  <h3 className="text-sm font-bold">{previewDoc.title} (Immutable Original)</h3>
                  <button onClick={() => setPreviewDoc(null)} className="text-xs text-slate-500 hover:underline">Close</button>
                </div>
                <img src={previewDoc.signed_preview_url} alt={previewDoc.title} className="w-full max-h-[380px] object-contain rounded-lg bg-slate-950" />
              </div>
            )}
          </div>

          <form onSubmit={handleUpload} className="lg:col-span-4 medth-card p-5 space-y-3 h-fit">
            <h2 className="text-sm font-bold text-[#17365D] dark:text-white flex items-center gap-2">
              <Upload className="w-4 h-4 text-[#159C91]" /> Upload Record to Vault
            </h2>
            <input placeholder="Document title" className="medth-input text-xs" required value={uploadTitle} onChange={(e) => setUploadTitle(e.target.value)} />
            <div className="grid grid-cols-2 gap-2">
              <select className="medth-input text-xs" value={uploadCategory} onChange={(e) => setUploadCategory(e.target.value)}>
                <option value="lab_report">Lab Report</option>
                <option value="blood_report">Blood Report</option>
                <option value="mri">MRI</option>
                <option value="ct_scan">CT Scan</option>
                <option value="xray">X-Ray</option>
                <option value="ultrasound">Ultrasound</option>
                <option value="prescription">Prescription</option>
                <option value="vaccination">Vaccination</option>
              </select>
              <select className="medth-input text-xs" value={uploadModality} onChange={(e) => setUploadModality(e.target.value)}>
                <option value="PDF">PDF</option>
                <option value="MRI">MRI</option>
                <option value="CT">CT</option>
                <option value="IMAGE">Image</option>
              </select>
            </div>
            <input placeholder="Originating facility" className="medth-input text-xs" value={uploadFacility} onChange={(e) => setUploadFacility(e.target.value)} />
            <input type="date" className="medth-input text-xs" value={uploadDate} onChange={(e) => setUploadDate(e.target.value)} />
            <input type="file" onChange={(e) => setUploadFile(e.target.files?.[0] || null)} className="text-xs w-full" required />
            <button type="submit" className="medth-btn-teal w-full text-xs">Encrypt & Store</button>
            <p className="text-[10px] text-slate-500">Original uploads are immutable with SHA-256 verification and short-lived HMAC-signed URLs.</p>
          </form>
        </div>
      )}

      {/* CONSENT & HOSPITAL A -> B REFERRALS */}
      {section === 'consent' && (
        <div className="space-y-6">
          {/* Pending Hospital A -> B Referrals */}
          {(referrals || []).length > 0 && (
            <div className="medth-card p-5 space-y-3">
              <h2 className="text-sm font-bold text-[#17365D] dark:text-white">Hospital A → Hospital B Referrals</h2>
              {referrals.map((r: any) => (
                <div key={r.id} className="p-4 rounded-lg border border-slate-200 dark:border-slate-700 flex flex-col md:flex-row justify-between gap-3">
                  <div className="text-xs space-y-1">
                    <p className="font-bold text-sm">{r.referring_hospital_name} → {r.receiving_hospital_name}</p>
                    <p className="text-slate-600 dark:text-slate-300">Reason: {r.reason}</p>
                    <p className="text-slate-500">Records requested: {r.selected_document_ids.length} · Referred by {r.referring_doctor_name}</p>
                    {r.hospital_a_archived && (
                      <p className="text-teal-600 font-medium">Hospital A active copy archived under legal retention policy.</p>
                    )}
                  </div>
                  <div className="flex flex-col items-end gap-2">
                    <StatusBadge status={r.status} />
                    {r.status === 'Pending Patient Consent' && (
                      <div className="flex gap-2">
                        <button onClick={() => decideReferral(r.id, true, r.selected_document_ids)} className="medth-btn-teal text-xs py-1.5">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Authorize & Share
                        </button>
                        <button onClick={() => decideReferral(r.id, false, [])} className="medth-btn-outline text-xs py-1.5 text-red-600">
                          <XCircle className="w-3.5 h-3.5" /> Decline
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="grid lg:grid-cols-12 gap-5">
            <form onSubmit={handleGrantConsent} className="lg:col-span-5 medth-card p-5 space-y-3 h-fit">
              <h3 className="text-sm font-bold">Grant New Sharing Consent</h3>
              <select className="medth-input text-xs" required value={consentHospId} onChange={(e) => setConsentHospId(e.target.value)}>
                <option value="">Select Hospital</option>
                {(hospitals || []).map((h: any) => <option key={h.id} value={h.id}>{h.name}</option>)}
              </select>
              <input value={consentPurpose} onChange={(e) => setConsentPurpose(e.target.value)} placeholder="Purpose" className="medth-input text-xs" required />
              <input type="number" min={1} max={365} value={consentDays} onChange={(e) => setConsentDays(Number(e.target.value))} className="medth-input text-xs" />
              <div className="text-xs space-y-1 max-h-36 overflow-y-auto">
                <p className="font-semibold text-slate-500">Select Vault Records (empty = none selected filter):</p>
                {(vaultDocs || []).map((d: any) => (
                  <label key={d.id} className="flex items-center gap-2">
                    <input type="checkbox" checked={consentDocIds.includes(d.id)} onChange={(e) => setConsentDocIds((prev) => e.target.checked ? [...prev, d.id] : prev.filter((x) => x !== d.id))} />
                    <span>{d.title}</span>
                  </label>
                ))}
              </div>
              <button type="submit" className="medth-btn-primary w-full text-xs">Grant Time-Bound Consent</button>
            </form>

            <div className="lg:col-span-7 space-y-4">
              <div className="medth-card p-5 space-y-3">
                <h3 className="text-sm font-bold">Active & Historical Consent Ledger</h3>
                {(consents || []).map((c: any) => (
                  <div key={c.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-700 flex items-center justify-between gap-3 text-xs">
                    <div>
                      <p className="font-semibold">{c.grantee_hospital_name || c.grantee_doctor_name || c.grantee_pharmacy_name}</p>
                      <p className="text-slate-500">{c.purpose} · Expires {c.expires_at.slice(0, 10)}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={c.status} />
                      {c.status === 'active' && (
                        <button onClick={() => revokeConsent(c.id)} className="text-red-600 font-semibold hover:underline">Revoke</button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
              <div className="medth-card p-5 space-y-2">
                <h3 className="text-sm font-bold">Append-Only Access History</h3>
                <div className="max-h-48 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800 text-xs">
                  {(accessHistory || []).map((ev: any) => (
                    <div key={ev.id} className="py-2 flex justify-between gap-2">
                      <span><strong>{ev.action}</strong> ({ev.accessor_role}) — {ev.reason}</span>
                      <span className="font-mono text-[10px] text-slate-400">{ev.occurred_at.slice(0, 16).replace('T', ' ')}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* APPOINTMENTS & DEMO VIDEO ROOM */}
      {section === 'appointments' && (
        <div className="grid lg:grid-cols-12 gap-5">
          <form onSubmit={bookAppointment} className="lg:col-span-4 medth-card p-5 space-y-3 h-fit">
            <h2 className="text-sm font-bold">Book Online / Offline Appointment</h2>
            <select className="medth-input text-xs" required value={bookHospId} onChange={(e) => { setBookHospId(e.target.value); setBookDocId(''); }}>
              <option value="">Choose Hospital</option>
              {(hospitals || []).map((h: any) => <option key={h.id} value={h.id}>{h.name}</option>)}
            </select>
            <select className="medth-input text-xs" required value={bookDocId} onChange={(e) => setBookDocId(e.target.value)}>
              <option value="">Choose Doctor</option>
              {(hospDoctors || []).map((d: any) => <option key={d.id} value={d.id}>{d.full_name} ({d.specialty} · ₹{d.consultation_fee})</option>)}
            </select>
            <div className="grid grid-cols-2 gap-2">
              <input type="date" className="medth-input text-xs" value={bookDate} onChange={(e) => setBookDate(e.target.value)} />
              <select className="medth-input text-xs" value={bookSlot} onChange={(e) => setBookSlot(e.target.value)}>
                {['09:00', '09:30', '10:00', '10:30', '11:00', '14:00', '15:00', '16:00'].map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
            <select className="medth-input text-xs" value={bookType} onChange={(e) => setBookType(e.target.value as 'online' | 'offline')}>
              <option value="online">Online (Demo Video / Chat Room)</option>
              <option value="offline">Offline Hospital Visit</option>
            </select>
            <input placeholder="Reason for visit" className="medth-input text-xs" value={bookReason} onChange={(e) => setBookReason(e.target.value)} />
            <button type="submit" className="medth-btn-primary w-full text-xs">Confirm Booking (Simulated Escrow)</button>
          </form>

          <div className="lg:col-span-8 space-y-4">
            {(myAppts || []).map((a: any) => (
              <div key={a.id} className="medth-card p-4 flex flex-col sm:flex-row justify-between gap-3 text-xs">
                <div>
                  <p className="font-bold text-sm text-[#17365D] dark:text-white">{a.doctor_name} <span className="text-slate-400 font-normal">({a.doctor_specialty})</span></p>
                  <p className="text-slate-500">{a.hospital_name} · {a.appointment_date} at {a.slot_time} · {a.appointment_type}</p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={a.status} />
                  <StatusBadge status={a.payment_status} />
                  {a.appointment_type === 'online' && (
                    <button onClick={() => setActiveRoomApptId(a.id)} className="medth-btn-teal text-[11px] py-1 px-2.5">
                      <Video className="w-3.5 h-3.5" /> Open Room
                    </button>
                  )}
                </div>
              </div>
            ))}

            {activeRoomApptId && roomData && (
              <div className="medth-card p-5 space-y-3 border-[#159C91]">
                <div className="flex justify-between items-center">
                  <h3 className="text-sm font-bold text-[#159C91]">Consultation Room — Demo WebRTC Mode</h3>
                  <button onClick={() => setActiveRoomApptId(null)} className="text-xs text-slate-500">Close</button>
                </div>
                <div className="rounded-lg bg-slate-900 text-slate-200 p-4 text-xs flex items-center justify-between">
                  <div>
                    <p className="font-mono font-bold text-teal-300">Room ID: {roomData.webrtc.room_id}</p>
                    <p className="text-[11px] text-slate-400 mt-1">{roomData.webrtc.disclaimer}</p>
                  </div>
                  <Video className="w-8 h-8 text-teal-400" />
                </div>
                <div className="max-h-40 overflow-y-auto space-y-2 p-2 bg-slate-50 dark:bg-slate-800/50 rounded-lg text-xs">
                  {roomData.messages.map((m: any, idx: number) => (
                    <div key={idx}><strong>{m.sender_name}:</strong> {m.text}</div>
                  ))}
                </div>
                <form onSubmit={sendChat} className="flex gap-2">
                  <input value={chatText} onChange={(e) => setChatText(e.target.value)} placeholder="Send secure consultation message..." className="medth-input text-xs" />
                  <button type="submit" className="medth-btn-primary text-xs px-3"><Send className="w-3.5 h-3.5" /></button>
                </form>
              </div>
            )}
          </div>
        </div>
      )}

      {/* UNIFIED HEALTH TIMELINE */}
      {section === 'timeline' && (
        <div className="medth-card p-5 space-y-3">
          <h2 className="text-base font-bold text-[#17365D] dark:text-white">Unified Chronological Health Timeline</h2>
          <div className="space-y-3">
            {(timeline || []).map((ev: any) => (
              <div key={ev.id} className="flex items-start justify-between gap-3 p-3 rounded-lg border border-slate-200 dark:border-slate-700 text-xs">
                <div>
                  <span className="font-mono text-[10px] uppercase text-[#159C91] font-bold">{ev.category} · {ev.date}</span>
                  <p className="font-bold text-sm mt-0.5">{ev.title}</p>
                  <p className="text-slate-500">{ev.subtitle}</p>
                </div>
                <StatusBadge status={ev.status} />
              </div>
            ))}
          </div>
        </div>
      )}

      {/* MEDICATION ADHERENCE */}
      {section === 'medications' && (
        <div className="space-y-5">
          <div className="grid md:grid-cols-2 gap-4">
            {(meds || []).map((m: any) => (
              <div key={m.id} className={`medth-card p-5 space-y-3 ${m.missed_count > 0 ? 'border-red-300 dark:border-red-800' : ''}`}>
                <div className="flex justify-between items-start">
                  <div>
                    <h3 className="text-base font-bold text-[#17365D] dark:text-white">{m.medicine_name}</h3>
                    <p className="text-xs text-slate-500">{m.dosage} · {m.frequency} · Rx {m.prescription_ref}</p>
                  </div>
                  <StatusBadge status={m.received_status} />
                </div>
                {m.unreceived_24h_alert && (
                  <div className="p-2.5 rounded-lg bg-amber-50 dark:bg-amber-950/50 border border-amber-200 text-xs flex justify-between items-center gap-2">
                    <span className="text-amber-800 dark:text-amber-200">Unreceived after 24h</span>
                    <button onClick={() => markReceived(m.id)} className="text-[#159C91] font-semibold hover:underline">Mark Received</button>
                  </div>
                )}
                <div className="flex items-center justify-between text-xs">
                  <span>Adherence: <strong>{m.adherence_rate}%</strong></span>
                  {m.missed_count > 0 && <span className="text-red-600 font-bold">{m.missed_count} Missed Dose(s)</span>}
                </div>
                <div className="flex gap-2">
                  <button onClick={() => logDose(m.id, 'Taken')} className="medth-btn-teal text-xs py-1.5 flex-1">Dose Taken</button>
                  <button onClick={() => logDose(m.id, 'Missed')} className="px-3 py-1.5 rounded-lg bg-red-600 text-white text-xs font-medium flex-1">Dose Missed</button>
                  <button onClick={() => logDose(m.id, 'Skipped')} className="medth-btn-outline text-xs py-1.5">Skip</button>
                </div>
              </div>
            ))}
          </div>

          <div className="medth-card p-5">
            <h3 className="text-sm font-bold mb-3">Upcoming Follow-Ups (1-Week Reschedule Window)</h3>
            <div className="space-y-2 text-xs">
              {(followUps || []).map((f: any) => (
                <div key={f.id} className="flex justify-between p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                  <span><strong>{f.milestone_title}</strong> — {f.doctor_name}</span>
                  <span className="font-mono">{f.scheduled_date} · <StatusBadge status={f.status} /></span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* PRESCRIPTIONS */}
      {section === 'prescriptions' && (
        <div className="space-y-3">
          {(myRxs || []).map((rx: any) => (
            <div key={rx.id} className="medth-card p-5 flex justify-between items-start gap-3">
              <div className="text-xs space-y-1">
                <p className="font-mono font-bold text-[#159C91]">{rx.rx_reference} · v{rx.current_version}</p>
                <p className="text-sm font-bold">{rx.diagnosis_summary}</p>
                <p className="text-slate-600 dark:text-slate-300">{rx.instructions}</p>
                <p className="text-slate-500">{rx.doctor_name} · {rx.hospital_name}</p>
              </div>
              <Link to="/pharmacy" className="medth-btn-teal text-xs">Check My Store</Link>
            </div>
          ))}
        </div>
      )}

      {/* VITALS */}
      {section === 'vitals' && (
        <div className="grid lg:grid-cols-12 gap-5">
          <form onSubmit={logVital} className="lg:col-span-4 medth-card p-5 space-y-3 h-fit">
            <h3 className="text-sm font-bold">Log Daily Vitals</h3>
            <input type="date" className="medth-input text-xs" value={vitalForm.recorded_date} onChange={(e) => setVitalForm({ ...vitalForm, recorded_date: e.target.value })} />
            <div className="grid grid-cols-2 gap-2">
              <input placeholder="Systolic BP" className="medth-input text-xs" value={vitalForm.systolic_bp} onChange={(e) => setVitalForm({ ...vitalForm, systolic_bp: e.target.value })} />
              <input placeholder="Diastolic BP" className="medth-input text-xs" value={vitalForm.diastolic_bp} onChange={(e) => setVitalForm({ ...vitalForm, diastolic_bp: e.target.value })} />
              <input placeholder="Glucose mg/dL" className="medth-input text-xs" value={vitalForm.blood_glucose_mg_dl} onChange={(e) => setVitalForm({ ...vitalForm, blood_glucose_mg_dl: e.target.value })} />
              <input placeholder="Heart Rate" className="medth-input text-xs" value={vitalForm.heart_rate_bpm} onChange={(e) => setVitalForm({ ...vitalForm, heart_rate_bpm: e.target.value })} />
            </div>
            <button type="submit" className="medth-btn-primary w-full text-xs">Save Reading</button>
          </form>
          <div className="lg:col-span-8 medth-card p-5">
            <h3 className="text-sm font-bold mb-3">Health Metrics Trend</h3>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={vitals || []}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                  <XAxis dataKey="recorded_date" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="systolic_bp" stroke="#17365D" strokeWidth={2} name="Systolic BP" />
                  <Line type="monotone" dataKey="blood_glucose_mg_dl" stroke="#159C91" strokeWidth={2} name="Glucose" />
                  <Line type="monotone" dataKey="heart_rate_bpm" stroke="#3978B8" strokeWidth={2} name="Heart Rate" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* PROFILE */}
      {section === 'profile' && profile && (
        <div className="medth-card p-6 max-w-2xl space-y-3 text-sm">
          <div className="flex items-center gap-3">
            <UserRound className="w-8 h-8 text-[#159C91]" />
            <div>
              <h2 className="text-lg font-bold">{profile.full_name}</h2>
              <p className="text-xs font-mono text-[#159C91]">{profile.medth_uid} · ABHA: {profile.abha_address || 'Not linked (Optional)'}</p>
            </div>
          </div>
          <div className="grid sm:grid-cols-2 gap-3 text-xs pt-3 border-t border-slate-200 dark:border-slate-800">
            <p><strong>Phone:</strong> {profile.phone}</p>
            <p><strong>DOB / Age:</strong> {profile.date_of_birth} ({profile.age})</p>
            <p><strong>Blood Group:</strong> {profile.blood_group}</p>
            <p><strong>Allergies:</strong> {profile.allergies_summary}</p>
            <p><strong>Emergency Contact:</strong> {profile.emergency_contact_name} ({profile.emergency_contact_phone})</p>
            <p><strong>Vaccinations:</strong> {profile.vaccination_status_summary}</p>
          </div>
        </div>
      )}
    </AppShell>
  );
}
