import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Building2, Stethoscope, UserRound, ShoppingBag, Shield, KeyRound, ArrowLeft, CheckCircle2 } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { apiRequest } from '../../lib/api';

const PORTAL_META: Record<string, { title: string; subtitle: string; icon: React.ReactNode; dest: string; demoUser: string; demoPass: string }> = {
  hospital: {
    title: 'Hospital Login',
    subtitle: 'Strict tenant-isolated hospital operations dashboard',
    icon: <Building2 className="w-6 h-6 text-[#17365D]" />,
    dest: '/hospital',
    demoUser: 'hospital.a',
    demoPass: 'Medth@123',
  },
  doctor: {
    title: 'Doctor Login & Registration',
    subtitle: 'Alias ID check-in, clinical workspace & Vitals/Lab Viewer',
    icon: <Stethoscope className="w-6 h-6 text-[#159C91]" />,
    dest: '/doctor',
    demoUser: 'dr.arjun',
    demoPass: 'Medth@123',
  },
  patient: {
    title: 'Patient Login',
    subtitle: 'Access your Central Health Vault, consents & adherence tracker',
    icon: <UserRound className="w-6 h-6 text-[#3978B8]" />,
    dest: '/patient',
    demoUser: 'patient.demo',
    demoPass: 'Medth@123',
  },
  pharmacy: {
    title: 'Pharmacist Login',
    subtitle: 'Manage inventory, verify prescriptions & respond to stock enquiries',
    icon: <ShoppingBag className="w-6 h-6 text-emerald-600" />,
    dest: '/pharmacy/manage',
    demoUser: 'pharmacy.demo',
    demoPass: 'Medth@123',
  },
  admin: {
    title: 'Restricted Admin / Developer Ops',
    subtitle: 'Isolated operations surface (production requires VPN + mTLS + WebAuthn MFA)',
    icon: <Shield className="w-6 h-6 text-amber-600" />,
    dest: '/ops/admin',
    demoUser: 'platform.admin',
    demoPass: 'Admin@Medth2026',
  },
};

export function PortalAuthPage() {
  const { portal = 'patient' } = useParams();
  const meta = PORTAL_META[portal] || PORTAL_META.patient;
  const navigate = useNavigate();
  const { login, setSessionFromTokens, toast } = useApp();

  const [mode, setMode] = useState<'login' | 'otp' | 'register'>('login');
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [otpTarget, setOtpTarget] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [demoOtpHint, setDemoOtpHint] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  // Registration state (Doctor / Patient)
  const [regSuccess, setRegSuccess] = useState<any>(null);
  const [regForm, setRegForm] = useState({
    full_name: '',
    username: '',
    password: '',
    primary_phone: '',
    secondary_phone: '',
    qualifications: '',
    specialty: 'General Medicine',
    medical_registration_id: '',
    associated_hospital_ids: [] as string[],
    date_of_birth: '',
    address: '',
  });

  const { data: hospitals } = useQuery({
    queryKey: ['public-hospitals'],
    queryFn: () => apiRequest('/hospitals/public'),
    enabled: mode === 'register' && portal === 'doctor',
  });

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(identifier, password, portal);
      toast(`Welcome to MEDth ${meta.title}`, 'success');
      navigate(meta.dest);
    } catch (err: any) {
      setError(err.message || 'Sign-in failed');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRequestOtp() {
    setError('');
    try {
      const res = await apiRequest('/auth/otp/request', {
        method: 'POST',
        body: JSON.stringify({ target: otpTarget, purpose: 'login' }),
      });
      setDemoOtpHint(res.demo_otp);
      toast('Simulated OTP generated (MVP mode).', 'info');
    } catch (err: any) {
      setError(err.message);
    }
  }

  async function handleVerifyOtp(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    try {
      const res = await apiRequest('/auth/otp/verify', {
        method: 'POST',
        body: JSON.stringify({ target: otpTarget, code: otpCode, purpose: 'login' }),
      });
      setSessionFromTokens(res.access_token, res.refresh_token, res.user);
      navigate(meta.dest);
    } catch (err: any) {
      setError(err.message);
    }
  }

  async function handleRegister(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      if (portal === 'doctor') {
        const res = await apiRequest('/auth/register/doctor', {
          method: 'POST',
          body: JSON.stringify({
            full_name: regForm.full_name,
            username: regForm.username,
            password: regForm.password,
            primary_phone: regForm.primary_phone,
            secondary_phone: regForm.secondary_phone || undefined,
            qualifications: regForm.qualifications,
            specialty: regForm.specialty,
            medical_registration_id: regForm.medical_registration_id,
            associated_hospital_ids: regForm.associated_hospital_ids,
          }),
        });
        setRegSuccess(res);
      } else {
        const res = await apiRequest('/auth/register/patient', {
          method: 'POST',
          body: JSON.stringify({
            full_name: regForm.full_name,
            username: regForm.username,
            password: regForm.password,
            phone: regForm.primary_phone,
            date_of_birth: regForm.date_of_birth || undefined,
            address: regForm.address || undefined,
          }),
        });
        setSessionFromTokens(res.access_token, res.refresh_token, res.user);
        navigate('/patient');
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#F7F9FC] dark:bg-slate-950 flex items-center justify-center p-4">
      <div className="w-full max-w-md space-y-4">
        <Link to="/" className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-[#17365D]">
          <ArrowLeft className="w-3.5 h-3.5" /> Back to MEDth Home
        </Link>

        <div className="medth-card p-6 sm:p-8">
          <div className="flex items-center gap-3 mb-6">
            <img src="/medth-logo.jpg" alt="MEDth" className="w-11 h-11 rounded-lg object-contain border border-slate-200 bg-white" />
            <div>
              <h1 className="text-lg font-bold text-[#17365D] dark:text-white leading-tight">{meta.title}</h1>
              <p className="text-xs text-slate-500">{meta.subtitle}</p>
            </div>
          </div>

          {regSuccess ? (
            <div className="text-center space-y-3 py-4">
              <CheckCircle2 className="w-12 h-12 text-emerald-500 mx-auto" />
              <h2 className="text-lg font-bold text-[#17365D] dark:text-white">Registration Successful</h2>
              <p className="text-xs text-slate-600 dark:text-slate-300">{regSuccess.message}</p>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs font-mono">
                Alias ID: <strong className="text-[#159C91]">{regSuccess.alias_id}</strong>
                <br />
                Verification: <span className="text-amber-600">Pending Admin Review</span>
              </div>
              <button onClick={() => { setRegSuccess(null); setMode('login'); }} className="medth-btn-primary w-full">
                Proceed to Login
              </button>
            </div>
          ) : (
            <>
              {/* Mode Switcher */}
              {portal !== 'admin' && (
                <div className="grid grid-cols-3 gap-1 p-1 rounded-lg bg-slate-100 dark:bg-slate-800 mb-5 text-xs font-medium">
                  <button
                    type="button"
                    onClick={() => setMode('login')}
                    className={`py-1.5 rounded-md ${mode === 'login' ? 'bg-white dark:bg-slate-900 text-[#17365D] dark:text-white shadow-sm' : 'text-slate-500'}`}
                  >
                    Password
                  </button>
                  <button
                    type="button"
                    onClick={() => setMode('otp')}
                    className={`py-1.5 rounded-md ${mode === 'otp' ? 'bg-white dark:bg-slate-900 text-[#17365D] dark:text-white shadow-sm' : 'text-slate-500'}`}
                  >
                    Phone OTP
                  </button>
                  {(portal === 'doctor' || portal === 'patient') && (
                    <button
                      type="button"
                      onClick={() => setMode('register')}
                      className={`py-1.5 rounded-md ${mode === 'register' ? 'bg-white dark:bg-slate-900 text-[#17365D] dark:text-white shadow-sm' : 'text-slate-500'}`}
                    >
                      Register
                    </button>
                  )}
                </div>
              )}

              {error && (
                <div className="mb-4 p-3 rounded-lg bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-800 text-xs text-red-700 dark:text-red-300">
                  {error}
                </div>
              )}

              {mode === 'login' && (
                <form onSubmit={handleLogin} className="space-y-4">
                  <div>
                    <label className="block text-xs font-medium mb-1">Username, Email, or Phone</label>
                    <input value={identifier} onChange={(e) => setIdentifier(e.target.value)} className="medth-input" required placeholder={meta.demoUser} />
                  </div>
                  <div>
                    <label className="block text-xs font-medium mb-1">Password</label>
                    <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="medth-input" required placeholder="••••••••" />
                  </div>
                  <button type="submit" disabled={submitting} className="medth-btn-primary w-full py-2.5">
                    {submitting ? 'Signing in...' : 'Sign In Securely'}
                  </button>
                  <p className="text-[11px] text-slate-500 flex items-center gap-1.5">
                    <KeyRound className="w-3.5 h-3.5 text-[#159C91]" />
                    Passkey / WebAuthn-ready. No facial biometrics stored.
                  </p>
                </form>
              )}

              {mode === 'otp' && (
                <form onSubmit={handleVerifyOtp} className="space-y-4">
                  <div>
                    <label className="block text-xs font-medium mb-1">Registered Phone or Username</label>
                    <div className="flex gap-2">
                      <input value={otpTarget} onChange={(e) => setOtpTarget(e.target.value)} className="medth-input" placeholder="+919876543210" required />
                      <button type="button" onClick={handleRequestOtp} className="medth-btn-outline shrink-0 text-xs">Send OTP</button>
                    </div>
                  </div>
                  {demoOtpHint && (
                    <div className="p-2.5 rounded-lg bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800 text-xs text-amber-800 dark:text-amber-200">
                      Simulated MVP OTP: <strong className="font-mono">{demoOtpHint}</strong>
                    </div>
                  )}
                  <div>
                    <label className="block text-xs font-medium mb-1">6-digit OTP Code</label>
                    <input value={otpCode} onChange={(e) => setOtpCode(e.target.value)} className="medth-input font-mono" placeholder="123456" required />
                  </div>
                  <button type="submit" className="medth-btn-teal w-full">Verify & Sign In</button>
                </form>
              )}

              {mode === 'register' && (
                <form onSubmit={handleRegister} className="space-y-3 max-h-[380px] overflow-y-auto pr-1">
                  <input placeholder="Full Name" className="medth-input" required value={regForm.full_name} onChange={(e) => setRegForm({ ...regForm, full_name: e.target.value })} />
                  <div className="grid grid-cols-2 gap-2">
                    <input placeholder="Username" className="medth-input" required value={regForm.username} onChange={(e) => setRegForm({ ...regForm, username: e.target.value })} />
                    <input type="password" placeholder="Password (min 6)" className="medth-input" required value={regForm.password} onChange={(e) => setRegForm({ ...regForm, password: e.target.value })} />
                  </div>
                  <input placeholder="Primary Verified Phone" className="medth-input" required value={regForm.primary_phone} onChange={(e) => setRegForm({ ...regForm, primary_phone: e.target.value })} />
                  {portal === 'doctor' ? (
                    <>
                      <input placeholder="Secondary Phone (Optional)" className="medth-input" value={regForm.secondary_phone} onChange={(e) => setRegForm({ ...regForm, secondary_phone: e.target.value })} />
                      <input placeholder="Educational Qualifications (e.g., MBBS, MD)" className="medth-input" required value={regForm.qualifications} onChange={(e) => setRegForm({ ...regForm, qualifications: e.target.value })} />
                      <div className="grid grid-cols-2 gap-2">
                        <input placeholder="Specialty" className="medth-input" required value={regForm.specialty} onChange={(e) => setRegForm({ ...regForm, specialty: e.target.value })} />
                        <input placeholder="Medical Reg ID" className="medth-input" required value={regForm.medical_registration_id} onChange={(e) => setRegForm({ ...regForm, medical_registration_id: e.target.value })} />
                      </div>
                      <div className="text-xs space-y-1">
                        <p className="font-medium text-slate-600 dark:text-slate-300">Associate Hospitals:</p>
                        {(hospitals || []).map((h: any) => (
                          <label key={h.id} className="flex items-center gap-2">
                            <input
                              type="checkbox"
                              checked={regForm.associated_hospital_ids.includes(h.id)}
                              onChange={(e) =>
                                setRegForm((prev) => ({
                                  ...prev,
                                  associated_hospital_ids: e.target.checked
                                    ? [...prev.associated_hospital_ids, h.id]
                                    : prev.associated_hospital_ids.filter((id) => id !== h.id),
                                }))
                              }
                            />
                            <span>{h.name}</span>
                          </label>
                        ))}
                      </div>
                    </>
                  ) : (
                    <>
                      <input type="date" className="medth-input" value={regForm.date_of_birth} onChange={(e) => setRegForm({ ...regForm, date_of_birth: e.target.value })} />
                      <input placeholder="Residential Address" className="medth-input" value={regForm.address} onChange={(e) => setRegForm({ ...regForm, address: e.target.value })} />
                    </>
                  )}
                  <button type="submit" disabled={submitting} className="medth-btn-primary w-full">
                    {submitting ? 'Submitting...' : 'Create Account'}
                  </button>
                </form>
              )}

              {/* Quick Demo Credential Filler */}
              <div className="mt-5 pt-4 border-t border-slate-200 dark:border-slate-800">
                <div className="flex items-center justify-between gap-2 text-xs text-slate-500">
                  <span>Demo: <code className="font-mono text-[#17365D] dark:text-blue-300">{meta.demoUser}</code> / <code className="font-mono">{meta.demoPass}</code></span>
                  <button
                    type="button"
                    onClick={() => {
                      setMode('login');
                      setIdentifier(meta.demoUser);
                      setPassword(meta.demoPass);
                    }}
                    className="text-[#159C91] font-semibold hover:underline"
                  >
                    Fill Demo
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
