import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Building2,
  Stethoscope,
  UserRound,
  ShoppingBag,
  ShieldCheck,
  FolderLock,
  Share2,
  Activity,
  Pill,
  Languages,
  Network,
  Lock,
  ArrowRight,
  Sun,
  Moon,
  Globe,
  CheckCircle2,
  AlertTriangle,
  Database,
  FileCheck2,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { LANGUAGE_LABELS, Language } from '../../i18n/translations';

export function LandingPage() {
  const { t, language, setLanguage, theme, toggleTheme } = useApp();
  const [typedLine, setTypedLine] = useState('');
  const secondLine = t('hero_line2');

  useEffect(() => {
    setTypedLine('');
    const chars = Array.from(secondLine); // Unicode-safe for Hindi & Bengali
    let idx = 0;
    let timer: ReturnType<typeof setTimeout>;
    const step = () => {
      if (idx < chars.length) {
        idx += 1;
        setTypedLine(chars.slice(0, idx).join(''));
        timer = setTimeout(step, 65);
      }
    };
    timer = setTimeout(step, 260);
    return () => clearTimeout(timer);
  }, [secondLine]);

  const portals = [
    {
      title: t('portal_hospital'),
      desc: t('portal_hospital_desc'),
      to: '/auth/hospital',
      icon: <Building2 className="w-6 h-6" />,
      color: 'text-[#17365D] dark:text-blue-300 bg-blue-50 dark:bg-blue-950/60 border-blue-200 dark:border-blue-800',
      btn: 'Hospital Portal',
    },
    {
      title: t('portal_doctor'),
      desc: t('portal_doctor_desc'),
      to: '/auth/doctor',
      icon: <Stethoscope className="w-6 h-6" />,
      color: 'text-[#159C91] bg-teal-50 dark:bg-teal-950/60 border-teal-200 dark:border-teal-800',
      btn: 'Doctor Workspace',
    },
    {
      title: t('portal_patient'),
      desc: t('portal_patient_desc'),
      to: '/auth/patient',
      icon: <UserRound className="w-6 h-6" />,
      color: 'text-[#3978B8] bg-sky-50 dark:bg-sky-950/60 border-sky-200 dark:border-sky-800',
      btn: 'Patient Vault',
    },
    {
      title: t('portal_store'),
      desc: t('portal_store_desc'),
      to: '/pharmacy',
      icon: <ShoppingBag className="w-6 h-6" />,
      color: 'text-emerald-700 dark:text-emerald-300 bg-emerald-50 dark:bg-emerald-950/60 border-emerald-200 dark:border-emerald-800',
      btn: 'Open My Store',
    },
  ];

  const features = [
    { icon: <FolderLock className="w-5 h-5" />, title: 'Patient Health Vault', desc: 'Patient-owned encrypted archive for labs, MRI, CT, X-rays, prescriptions, and vaccinations with auto-sync.' },
    { icon: <Share2 className="w-5 h-5" />, title: 'Consent-Driven Sharing', desc: 'Granular per-document, per-purpose sharing with revocation enforced directly at the backend API layer.' },
    { icon: <Stethoscope className="w-5 h-5" />, title: 'Doctor Workspace', desc: 'Alias ID & QR check-in, appointments, versioned prescriptions, operations, and post-op follow-up timelines.' },
    { icon: <Activity className="w-5 h-5" />, title: 'Diagnostic Viewer', desc: '7-stage lab pipeline, immutable imaging originals, OHIF/DICOM-ready viewer, vitals charts & red-flag overlays.' },
    { icon: <Pill className="w-5 h-5" />, title: 'Medication Adherence', desc: 'Dose Taken/Missed/Skipped logging, red missed-dose flags, and 24-hour unreceived medicine reminders.' },
    { icon: <ShoppingBag className="w-5 h-5" />, title: 'Privacy-Safe Pharmacy', desc: 'Opt-in stock enquiries without broadcasting full medical histories; backend-enforced Rx verification.' },
    { icon: <Languages className="w-5 h-5" />, title: 'Multilingual Accessibility', desc: 'Instant English, Hindi, and Bengali UI switching with zero page reloads and preserved form state.' },
    { icon: <Network className="w-5 h-5" />, title: 'ABDM Roadmap', desc: 'Schema & HIE-CM v3 adapter prepared for ABHA, HPR, and HFR while keeping Health Vault independent.' },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-[#F7F9FC] dark:bg-slate-950">
      {/* Compact Emergency Notice */}
      <div className="bg-[#17365D] text-blue-100 text-[11px] py-1.5 px-4 flex items-center justify-center gap-2">
        <AlertTriangle className="w-3.5 h-3.5 text-amber-300 shrink-0" />
        <span>{t('er_banner')}</span>
      </div>

      {/* Public Navigation (Admin/Ops intentionally NOT listed here) */}
      <header className="sticky top-0 z-30 bg-white/95 dark:bg-slate-900/95 backdrop-blur border-b border-slate-200 dark:border-slate-800">
        <div className="max-w-7xl mx-auto px-4 lg:px-6 h-16 flex items-center justify-between gap-4">
          <Link to="/" className="flex items-center gap-2.5">
            <img src="/medth-logo.jpg" alt="MEDth Logo" className="w-10 h-10 rounded-lg object-contain bg-white border border-slate-200" />
            <div>
              <span className="text-lg font-extrabold tracking-tight text-[#17365D] dark:text-white">MED</span>
              <span className="text-lg font-extrabold tracking-tight text-[#159C91]">th</span>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-slate-600 dark:text-slate-300">
            <a href="#home" className="hover:text-[#17365D] dark:hover:text-white">{t('nav_home')}</a>
            <a href="#about" className="hover:text-[#17365D] dark:hover:text-white">{t('nav_about')}</a>
            <a href="#features" className="hover:text-[#17365D] dark:hover:text-white">{t('nav_features')}</a>
            <a href="#network" className="hover:text-[#17365D] dark:hover:text-white">{t('nav_network')}</a>
            <a href="#contact" className="hover:text-[#17365D] dark:hover:text-white">{t('nav_contact')}</a>
          </nav>

          <div className="flex items-center gap-2">
            <div className="flex items-center gap-1 border border-slate-200 dark:border-slate-700 rounded-lg px-2 py-1 bg-slate-50 dark:bg-slate-800">
              <Globe className="w-3.5 h-3.5 text-slate-500" />
              <select
                aria-label="Language"
                value={language}
                onChange={(e) => setLanguage(e.target.value as Language)}
                className="bg-transparent text-xs font-medium text-slate-700 dark:text-slate-200 focus:outline-none"
              >
                {(Object.keys(LANGUAGE_LABELS) as Language[]).map((code) => (
                  <option key={code} value={code} className="text-slate-900">{LANGUAGE_LABELS[code]}</option>
                ))}
              </select>
            </div>
            <button onClick={toggleTheme} aria-label="Toggle theme" className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300">
              {theme === 'light' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
            </button>
            <a href="#portals" className="medth-btn-primary text-xs px-3.5 py-2">{t('nav_login')}</a>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section id="home" className="bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800">
        <div className="max-w-7xl mx-auto px-4 lg:px-6 py-16 lg:py-20 grid lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-teal-50 dark:bg-teal-950/60 border border-teal-200 dark:border-teal-800 text-[#159C91] text-xs font-semibold">
              <ShieldCheck className="w-4 h-4" />
              Unified Product Blueprint v2.2 · Privacy-First HealthTech
            </div>
            <h1 className="hero-headline text-3xl sm:text-5xl font-bold text-[#17365D] dark:text-white leading-[1.18]">
              <span className="block">{t('hero_line1')}</span>
              <span className="block mt-1.5 text-[#159C91] min-h-[1.2em]">
                {typedLine}
                <span className="typing-cursor" aria-hidden="true" />
              </span>
            </h1>
            <p className="text-base sm:text-lg text-slate-600 dark:text-slate-300 max-w-2xl leading-relaxed">
              {t('hero_subtitle')}
            </p>
            <p className="text-xs font-semibold tracking-wide uppercase text-[#159C91]">
              "One Connected Healthcare Ecosystem. Complete Control Over Your Health Data."
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <a href="#features" className="medth-btn-primary px-5 py-2.5">
                {t('hero_cta_primary')} <ArrowRight className="w-4 h-4" />
              </a>
              <a href="#portals" className="medth-btn-outline px-5 py-2.5">
                {t('hero_cta_secondary')}
              </a>
            </div>
          </div>

          <div className="lg:col-span-5">
            <div className="medth-card p-3 bg-slate-50 dark:bg-slate-950">
              <img
                src="/medth-architecture.png"
                alt="MEDth Unified Privacy-First HealthTech Blueprint"
                className="w-full rounded-lg border border-slate-200 dark:border-slate-800 object-cover"
              />
              <p className="text-[11px] text-slate-500 mt-2 text-center">
                Tenant-isolated Hospital & Doctor ops · Central Patient Vault · Consented Pharmacy Fulfillment
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Four Primary Entry Portals */}
      <section id="portals" className="max-w-7xl mx-auto px-4 lg:px-6 py-16 w-full">
        <div className="max-w-2xl mb-10">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#159C91]">Four Connected Portals</p>
          <h2 className="text-2xl sm:text-3xl font-bold text-[#17365D] dark:text-white mt-1">
            Role-Specific Infrastructure, One Shared Ecosystem
          </h2>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {portals.map((p) => (
            <div key={p.to} className="medth-card p-6 flex flex-col justify-between hover:border-[#3978B8] transition-colors">
              <div>
                <div className={`w-12 h-12 rounded-xl border flex items-center justify-center mb-4 ${p.color}`}>
                  {p.icon}
                </div>
                <h3 className="text-base font-bold text-[#17365D] dark:text-white">{p.title}</h3>
                <p className="text-sm text-slate-600 dark:text-slate-400 mt-2 leading-relaxed">{p.desc}</p>
              </div>
              <Link to={p.to} className="mt-6 medth-btn-primary w-full text-xs">
                {p.btn} <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          ))}
        </div>
      </section>

      {/* Features Grid */}
      <section id="features" className="bg-white dark:bg-slate-900 border-y border-slate-200 dark:border-slate-800 py-16">
        <div className="max-w-7xl mx-auto px-4 lg:px-6">
          <div className="max-w-2xl mb-10">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#3978B8]">Platform Capabilities</p>
            <h2 className="text-2xl sm:text-3xl font-bold text-[#17365D] dark:text-white mt-1">
              Built for Clinical Continuity & Data Integrity
            </h2>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {features.map((f) => (
              <div key={f.title} className="p-5 rounded-xl border border-slate-200 dark:border-slate-800 bg-[#F7F9FC] dark:bg-slate-950">
                <div className="text-[#159C91] mb-3">{f.icon}</div>
                <h3 className="text-sm font-bold text-[#17365D] dark:text-white">{f.title}</h3>
                <p className="text-xs text-slate-600 dark:text-slate-400 mt-1.5 leading-relaxed">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How MEDth Works (Hospital A -> Vault -> Consent -> Hospital B -> Pharmacy) */}
      <section id="network" className="max-w-7xl mx-auto px-4 lg:px-6 py-16 w-full">
        <div id="about" className="max-w-2xl mb-10">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#159C91]">How MEDth Works</p>
          <h2 className="text-2xl sm:text-3xl font-bold text-[#17365D] dark:text-white mt-1">
            Eliminating Fragmented Records Across Institutions
          </h2>
        </div>
        <div className="grid md:grid-cols-4 gap-4">
          {[
            { step: '01', title: 'Care at Hospital A', desc: 'Hospital A generates prescriptions, labs, and MRI reports, automatically syncing verified records into the patient’s central Vault.' },
            { step: '02', title: 'Patient Health Vault', desc: 'The patient holds complete custody of immutable originals organized by category, modality, date, and facility.' },
            { step: '03', title: 'Consented Referral to B', desc: 'When referred, the patient selects which documents to share with Hospital B. Hospital A’s active copy archives under retention rules.' },
            { step: '04', title: 'Fulfillment & Adherence', desc: 'Opt-in stock enquiries query nearby pharmacies without exposing full history. Confirming receipt launches dose tracking.' },
          ].map((item) => (
            <div key={item.step} className="medth-card p-5 relative">
              <span className="text-xs font-mono font-bold text-[#159C91]">STEP {item.step}</span>
              <h3 className="text-sm font-bold text-[#17365D] dark:text-white mt-2">{item.title}</h3>
              <p className="text-xs text-slate-600 dark:text-slate-400 mt-1.5 leading-relaxed">{item.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Privacy & Security Matrix */}
      <section className="bg-[#17365D] text-white py-16">
        <div className="max-w-7xl mx-auto px-4 lg:px-6 grid lg:grid-cols-12 gap-8 items-start">
          <div className="lg:col-span-5 space-y-3">
            <p className="text-xs font-semibold uppercase tracking-wider text-teal-300">Privacy-First Architecture</p>
            <h2 className="text-2xl sm:text-3xl font-bold">Engineered for Isolation & Auditability</h2>
            <p className="text-sm text-blue-100 leading-relaxed">
              MEDth enforces strict hospital tenant isolation, consent checks, encrypted storage, and append-only audit logs in the backend architecture.
              Formal compliance certifications (e.g., DPDP/HIPAA audits) are tracked as future governance milestones rather than claimed prematurely.
            </p>
          </div>
          <div className="lg:col-span-7 grid sm:grid-cols-2 gap-4">
            {[
              { icon: <Database className="w-5 h-5 text-teal-300" />, title: 'Tenant Isolation (API + DB RLS)', desc: 'Unique hospital_id scoping on every query plus PostgreSQL Row-Level Security policies.' },
              { icon: <Lock className="w-5 h-5 text-teal-300" />, title: 'Encryption & Signed URLs', desc: 'TLS 1.3 in transit, AES-256 at rest, and short-lived HMAC-signed document URLs.' },
              { icon: <FileCheck2 className="w-5 h-5 text-teal-300" />, title: 'Append-Only Audit Trails', desc: 'Every access, download, consent change, referral, and admin action is immutably logged.' },
              { icon: <CheckCircle2 className="w-5 h-5 text-teal-300" />, title: 'Isolated Admin / Ops Surface', desc: 'Privileged operations are excluded from public navigation and prepared for VPN + mTLS + WebAuthn MFA.' },
            ].map((c) => (
              <div key={c.title} className="rounded-xl bg-white/10 border border-white/15 p-4">
                <div className="mb-2">{c.icon}</div>
                <h3 className="text-sm font-semibold">{c.title}</h3>
                <p className="text-xs text-blue-100 mt-1">{c.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer id="contact" className="bg-white dark:bg-slate-900 border-t border-slate-200 dark:border-slate-800 py-10">
        <div className="max-w-7xl mx-auto px-4 lg:px-6 flex flex-col md:flex-row justify-between gap-6">
          <div className="flex items-center gap-3">
            <img src="/medth-logo.jpg" alt="MEDth" className="w-9 h-9 rounded-lg object-contain bg-white border border-slate-200" />
            <div>
              <p className="text-sm font-bold text-[#17365D] dark:text-white">MEDth Healthcare Ecosystem</p>
              <p className="text-xs text-slate-500">support@medth.example · Synthetic MVP Demo Platform</p>
            </div>
          </div>
          <div className="flex flex-wrap gap-5 text-xs font-medium text-slate-600 dark:text-slate-400">
            <a href="#about" className="hover:text-[#17365D]">About MEDth</a>
            <a href="#contact" className="hover:text-[#17365D]">Contact</a>
            <a href="#features" className="hover:text-[#17365D]">Privacy Policy</a>
            <a href="#features" className="hover:text-[#17365D]">Terms of Service</a>
            <a href="#features" className="hover:text-[#17365D]">Accessibility</a>
            <a href="#contact" className="hover:text-[#17365D]">Support</a>
          </div>
        </div>
      </footer>
    </div>
  );
}
