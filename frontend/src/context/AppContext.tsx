import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { apiRequest, clearStoredTokens, getStoredTokens, setStoredTokens } from '../lib/api';
import { Language, TRANSLATIONS } from '../i18n/translations';

export interface AuthUser {
  id: string;
  username: string;
  full_name: string;
  email?: string;
  phone?: string;
  role: 'patient' | 'doctor' | 'hospital_admin' | 'hospital_staff' | 'pharmacist' | 'platform_admin' | 'developer_ops';
  preferred_language: Language;
  hospital_id?: string | null;
  hospital_name?: string | null;
  pharmacy_id?: string | null;
  doctor_id?: string | null;
  patient_id?: string | null;
  alias_id?: string | null;
  medth_uid?: string | null;
  presence_status?: string | null;
  verification_status?: string | null;
  is_verified?: boolean;
}

interface ToastItem {
  id: string;
  message: string;
  type: 'success' | 'error' | 'info';
}

interface AppContextValue {
  user: AuthUser | null;
  authLoading: boolean;
  login: (identifier: string, password: string, portalType?: string) => Promise<AuthUser>;
  setSessionFromTokens: (access: string, refresh: string, user: AuthUser) => void;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  language: Language;
  setLanguage: (lang: Language) => void;
  t: (key: string) => string;
  theme: 'light' | 'dark';
  toggleTheme: () => void;
  toast: (message: string, type?: 'success' | 'error' | 'info') => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [language, setLangState] = useState<Language>(() => {
    const saved = localStorage.getItem('medth_lang');
    return saved === 'hi' || saved === 'bn' ? saved : 'en';
  });
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    return localStorage.getItem('medth_theme') === 'dark' ? 'dark' : 'light';
  });
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark');
    localStorage.setItem('medth_theme', theme);
  }, [theme]);

  const toast = useCallback((message: string, type: 'success' | 'error' | 'info' = 'info') => {
    const id = `${Date.now()}-${Math.random()}`;
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => setToasts((prev) => prev.filter((x) => x.id !== id)), 4000);
  }, []);

  const refreshUser = useCallback(async () => {
    const { access } = getStoredTokens();
    if (!access) {
      setUser(null);
      setAuthLoading(false);
      return;
    }
    try {
      const me = await apiRequest<AuthUser>('/auth/me');
      setUser(me);
    } catch {
      clearStoredTokens();
      setUser(null);
    } finally {
      setAuthLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const setLanguage = useCallback((lang: Language) => {
    // Switching language updates React context ONLY — never reloads page or destroys unsaved forms
    setLangState(lang);
    localStorage.setItem('medth_lang', lang);
    document.documentElement.lang = lang;
    if (getStoredTokens().access) {
      apiRequest('/auth/language', {
        method: 'PATCH',
        body: JSON.stringify({ language: lang }),
      }).catch(() => {});
    }
  }, []);

  const t = useCallback(
    (key: string) => TRANSLATIONS[language][key] || TRANSLATIONS.en[key] || key,
    [language],
  );

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'light' ? 'dark' : 'light'));
  }, []);

  const login = useCallback(async (identifier: string, password: string, portalType?: string) => {
    const res = await apiRequest('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ identifier, password, portal_type: portalType }),
    });
    setStoredTokens(res.access_token, res.refresh_token);
    setUser(res.user);
    return res.user as AuthUser;
  }, []);

  const setSessionFromTokens = useCallback((access: string, refresh: string, nextUser: AuthUser) => {
    setStoredTokens(access, refresh);
    setUser(nextUser);
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiRequest('/auth/logout', { method: 'POST' });
    } catch {
      // ignore
    }
    clearStoredTokens();
    setUser(null);
    toast('Signed out securely.', 'info');
  }, [toast]);

  return (
    <AppContext.Provider
      value={{
        user,
        authLoading,
        login,
        setSessionFromTokens,
        logout,
        refreshUser,
        language,
        setLanguage,
        t,
        theme,
        toggleTheme,
        toast,
      }}
    >
      {children}
      {/* Toast Stack */}
      <div className="fixed bottom-4 left-4 z-50 flex flex-col gap-2 max-w-sm">
        {toasts.map((item) => (
          <div
            key={item.id}
            role="status"
            className={`px-4 py-3 rounded-lg shadow-lg text-sm font-medium border ${
              item.type === 'success'
                ? 'bg-emerald-600 text-white border-emerald-500'
                : item.type === 'error'
                  ? 'bg-red-600 text-white border-red-500'
                  : 'bg-[#17365D] text-white border-[#3978B8]'
            }`}
          >
            {item.message}
          </div>
        ))}
      </div>
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProvider');
  return ctx;
}
