import React from 'react';
import { Routes, Route, Navigate, useParams } from 'react-router-dom';
import { Sidebar } from './components/layout/Sidebar';
import { TopBar } from './components/layout/TopBar';
import { DashboardPage } from './pages/DashboardPage';
import { NewAnalysisPage } from './pages/NewAnalysisPage';
import { WorkspacePage } from './pages/WorkspacePage';
import { SettingsPage } from './pages/SettingsPage';
import { LoginPage } from './pages/LoginPage';

const isAuthenticated = () => !!localStorage.getItem('iqwave_token');

const RequireAuth: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  if (!isAuthenticated()) return <Navigate to="/login" replace />;
  return <>{children}</>;
};

const AppShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const params = useParams<{ id?: string }>();
  return (
    <div className="app-shell">
      <TopBar />
      <Sidebar projectId={params.id} />
      <main className="main-content">{children}</main>
    </div>
  );
};

const App: React.FC = () => {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/"
        element={
          <RequireAuth>
            <AppShell>
              <DashboardPage />
            </AppShell>
          </RequireAuth>
        }
      />
      <Route
        path="/new"
        element={
          <RequireAuth>
            <AppShell>
              <NewAnalysisPage />
            </AppShell>
          </RequireAuth>
        }
      />
      <Route
        path="/workspace/:id/:tab"
        element={
          <RequireAuth>
            <AppShell>
              <WorkspacePage />
            </AppShell>
          </RequireAuth>
        }
      />
      <Route
        path="/workspace/:id"
        element={<Navigate to="spectral" replace />}
      />
      <Route
        path="/settings"
        element={
          <RequireAuth>
            <AppShell>
              <SettingsPage />
            </AppShell>
          </RequireAuth>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
};

export default App;
