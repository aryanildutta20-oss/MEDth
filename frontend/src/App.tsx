import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AppProvider, useApp } from './context/AppContext';
import { MedthAIWidget } from './components/shared/MedthAIWidget';
import { LandingPage } from './pages/public/LandingPage';
import { PortalAuthPage } from './pages/public/PortalAuthPage';
import { HospitalDashboard } from './pages/hospital/HospitalDashboard';
import { DoctorWorkspace } from './pages/doctor/DoctorWorkspace';
import { PatientPortal } from './pages/patient/PatientPortal';
import { MyStorePage } from './pages/pharmacy/MyStorePage';
import { AdminOpsPortal } from './pages/admin/AdminOpsPortal';

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

function ProtectedRoute({
  roles,
  loginPath,
  children,
}: {
  roles: string[];
  loginPath: string;
  children: React.ReactNode;
}) {
  const { user, authLoading } = useApp();
  if (authLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">
        Loading MEDth workspace...
      </div>
    );
  }
  if (!user) return <Navigate to={loginPath} replace />;
  if (!roles.includes(user.role)) return <Navigate to={loginPath} replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppProvider>
        <BrowserRouter>
          <Routes>
            {/* Public Landing & Auth */}
            <Route path="/" element={<LandingPage />} />
            <Route path="/auth/:portal" element={<PortalAuthPage />} />

            {/* Hospital Portal (Tenant-Isolated) */}
            <Route
              path="/hospital/*"
              element={
                <ProtectedRoute roles={['hospital_admin', 'hospital_staff']} loginPath="/auth/hospital">
                  <HospitalDashboard />
                </ProtectedRoute>
              }
            />

            {/* Doctor Workspace */}
            <Route
              path="/doctor/*"
              element={
                <ProtectedRoute roles={['doctor']} loginPath="/auth/doctor">
                  <DoctorWorkspace />
                </ProtectedRoute>
              }
            />

            {/* Patient Portal & Health Vault */}
            <Route
              path="/patient"
              element={
                <ProtectedRoute roles={['patient']} loginPath="/auth/patient">
                  <PatientPortal defaultSection="vitals" />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/vault"
              element={
                <ProtectedRoute roles={['patient']} loginPath="/auth/patient">
                  <PatientPortal defaultSection="vault" />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/consent"
              element={
                <ProtectedRoute roles={['patient']} loginPath="/auth/patient">
                  <PatientPortal defaultSection="consent" />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/appointments"
              element={
                <ProtectedRoute roles={['patient']} loginPath="/auth/patient">
                  <PatientPortal defaultSection="appointments" />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/timeline"
              element={
                <ProtectedRoute roles={['patient']} loginPath="/auth/patient">
                  <PatientPortal defaultSection="timeline" />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/medications"
              element={
                <ProtectedRoute roles={['patient']} loginPath="/auth/patient">
                  <PatientPortal defaultSection="medications" />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/prescriptions"
              element={
                <ProtectedRoute roles={['patient']} loginPath="/auth/patient">
                  <PatientPortal defaultSection="prescriptions" />
                </ProtectedRoute>
              }
            />

            {/* My Store — Pharmacy Portal */}
            <Route path="/pharmacy" element={<MyStorePage />} />
            <Route
              path="/pharmacy/manage"
              element={
                <ProtectedRoute roles={['pharmacist']} loginPath="/auth/pharmacy">
                  <MyStorePage pharmacistMode />
                </ProtectedRoute>
              }
            />

            {/* Isolated Admin / Developer Operations (NOT in public navigation) */}
            <Route
              path="/ops/admin"
              element={
                <ProtectedRoute roles={['platform_admin', 'developer_ops']} loginPath="/auth/admin">
                  <AdminOpsPortal />
                </ProtectedRoute>
              }
            />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>

          {/* Persistent Multilingual Non-Diagnostic Navigation Assistant */}
          <MedthAIWidget />
        </BrowserRouter>
      </AppProvider>
    </QueryClientProvider>
  );
}
