import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Bell,
  Globe,
  LogOut,
  Menu,
  Moon,
  Sun,
  X,
  AlertTriangle,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { LANGUAGE_LABELS, Language } from '../../i18n/translations';
import { apiRequest } from '../../lib/api';

export interface NavItem {
  label: string;
  to: string;
  icon: React.ReactNode;
}

export function AppShell({
  portalTitle,
  portalBadge,
  navItems,
  children,
}: {
  portalTitle: string;
  portalBadge?: string;
  navItems: NavItem[];
  children: React.ReactNode;
}) {
  const { user, logout, language, setLanguage, theme, toggleTheme, t } = useApp();
  const location = useLocation();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);

  const { data: notifData, refetch: refetchNotifs } = useQuery({
    queryKey: ['notifications', user?.id],
    queryFn: () => apiRequest('/notifications'),
    enabled: !!user,
    refetchInterval: 30000,
  });

  async function markAllRead() {
    await apiRequest('/notifications/read-all', { method: 'POST' });
    refetchNotifs();
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#F7F9FC] dark:bg-slate-950">
      {/* Compact Emergency Banner */}
      <div className="bg-[#17365D] text-blue-100 text-[11px] px-4 py-1 flex items-center justify-center gap-2">
        <AlertTriangle className="w-3.5 h-3.5 text-amber-300 shrink-0" />
        <span>{t('er_banner')}</span>
      </div>

      {/* Top Header */}
      <header className="sticky top-0 z-30 h-16 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 px-4 lg:px-6 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <button
            onClick={() => setSidebarOpen((v) => !v)}
            className="lg:hidden p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Toggle navigation"
          >
            {sidebarOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
          <Link to="/" className="flex items-center gap-2.5">
            <img src="/medth-logo.jpg" alt="MEDth" className="w-9 h-9 rounded-lg object-contain bg-white border border-slate-200" />
            <div className="hidden sm:block">
              <p className="text-sm font-bold text-[#17365D] dark:text-white leading-tight">{portalTitle}</p>
              {portalBadge && <p className="text-[11px] text-[#159C91] font-medium">{portalBadge}</p>}
            </div>
          </Link>
        </div>

        <div className="flex items-center gap-2">
          {/* Language Switcher (never reloads page or wipes forms) */}
          <div className="flex items-center gap-1 border border-slate-200 dark:border-slate-700 rounded-lg px-2 py-1 bg-slate-50 dark:bg-slate-800">
            <Globe className="w-3.5 h-3.5 text-slate-500" />
            <select
              aria-label="Select language"
              value={language}
              onChange={(e) => setLanguage(e.target.value as Language)}
              className="bg-transparent text-xs font-medium text-slate-700 dark:text-slate-200 focus:outline-none cursor-pointer"
            >
              {(Object.keys(LANGUAGE_LABELS) as Language[]).map((code) => (
                <option key={code} value={code} className="text-slate-900">
                  {LANGUAGE_LABELS[code]}
                </option>
              ))}
            </select>
          </div>

          <button
            onClick={toggleTheme}
            aria-label="Toggle light or dark mode"
            className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            {theme === 'light' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
          </button>

          {user && (
            <div className="relative">
              <button
                onClick={() => setNotifOpen((v) => !v)}
                aria-label="Open notifications"
                className="relative p-2 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <Bell className="w-4 h-4" />
                {(notifData?.unread_count || 0) > 0 && (
                  <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-red-600 text-white text-[10px] font-bold flex items-center justify-center">
                    {notifData.unread_count}
                  </span>
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 medth-card shadow-xl z-40 overflow-hidden">
                  <div className="px-3 py-2 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
                    <span className="text-xs font-semibold">{t('notifications')}</span>
                    <button onClick={markAllRead} className="text-[11px] text-[#3978B8] hover:underline">
                      Mark all read
                    </button>
                  </div>
                  <div className="max-h-72 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800">
                    {(notifData?.items || []).length === 0 ? (
                      <p className="p-4 text-xs text-slate-500 text-center">No notifications yet.</p>
                    ) : (
                      (notifData?.items || []).map((n: any) => (
                        <button
                          key={n.id}
                          onClick={() => {
                            if (n.action_route) navigate(n.action_route);
                            setNotifOpen(false);
                          }}
                          className={`w-full text-left px-3 py-2.5 hover:bg-slate-50 dark:hover:bg-slate-800/60 ${!n.is_read ? 'bg-blue-50/50 dark:bg-blue-950/20' : ''}`}
                        >
                          <p className="text-xs font-semibold text-slate-800 dark:text-slate-100">{n.title}</p>
                          <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">{n.message}</p>
                          <p className="text-[10px] text-[#159C91] mt-1">
                            In-app live · External SMS/Email simulated
                          </p>
                        </button>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          {user && (
            <button
              onClick={async () => {
                await logout();
                navigate('/');
              }}
              className="medth-btn-outline text-xs py-1.5 px-3"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span className="hidden md:inline">{t('logout')}</span>
            </button>
          )}
        </div>
      </header>

      {/* Main Layout */}
      <div className="flex flex-1">
        <aside
          className={`fixed lg:static inset-y-0 left-0 z-20 w-64 bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 pt-20 lg:pt-4 pb-6 px-3 transform transition-transform lg:translate-x-0 ${
            sidebarOpen ? 'translate-x-0' : '-translate-x-full'
          }`}
        >
          {user && (
            <div className="mb-4 px-3 py-2.5 rounded-lg bg-[#F7F9FC] dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700">
              <p className="text-xs font-semibold text-slate-900 dark:text-white truncate">{user.full_name}</p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 capitalize">{user.role.replace('_', ' ')}</p>
              {user.alias_id && <p className="text-[10px] font-mono text-[#159C91] mt-0.5">{user.alias_id}</p>}
              {user.medth_uid && <p className="text-[10px] font-mono text-[#3978B8] mt-0.5">{user.medth_uid}</p>}
            </div>
          )}
          <nav className="space-y-1">
            {navItems.map((item) => {
              const active = location.pathname === item.to;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  onClick={() => setSidebarOpen(false)}
                  className={`flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                    active
                      ? 'bg-[#17365D] text-white dark:bg-[#3978B8]'
                      : 'text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'
                  }`}
                >
                  {item.icon}
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </aside>

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto overflow-x-hidden">{children}</main>
      </div>
    </div>
  );
}
