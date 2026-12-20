import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useLogin, useRegister } from '../api/hooks';

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const login = useLogin();
  const register = useRegister();

  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      if (mode === 'login') {
        await login.mutateAsync({ email, password });
        navigate('/');
      } else {
        await register.mutateAsync({ email, password });
        await login.mutateAsync({ email, password });
        navigate('/');
      }
    } catch {
      setError(mode === 'login' ? 'Invalid credentials' : 'Registration failed — email may already exist.');
    }
  };

  return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '2rem', background: 'var(--bg-base)' }}>
      <div style={{ width: '100%', maxWidth: 400 }}>
        {/* Logo */}
        <div style={{ textAlign: 'center', marginBottom: '2.5rem' }}>
          <div style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'center', width: 56, height: 56, borderRadius: 14, background: 'rgba(57,255,136,0.08)', border: '1px solid rgba(57,255,136,0.2)', marginBottom: '1rem' }}>
            <svg width="28" height="28" viewBox="0 0 28 28" fill="none" style={{ color: 'var(--accent-signal)' }}>
              <path d="M2 14 Q5.5 5 9 14 Q12.5 23 16 14 Q19.5 5 26 14" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" fill="none"/>
            </svg>
          </div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 700, marginBottom: '0.375rem' }}>IQ_Wave</h1>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>RF Signal Analysis Platform</p>
        </div>

        <div className="panel">
          {/* Mode toggle */}
          <div className="tab-bar" style={{ marginBottom: '1.5rem' }}>
            <button className={`tab ${mode === 'login' ? 'active' : ''}`} onClick={() => setMode('login')}>Sign In</button>
            <button className={`tab ${mode === 'register' ? 'active' : ''}`} onClick={() => setMode('register')}>Register</button>
          </div>

          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div className="form-group">
              <label className="form-label">Email</label>
              <input className="form-input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required placeholder="analyst@domain.com" autoComplete="email" />
            </div>
            <div className="form-group">
              <label className="form-label">Password</label>
              <input className="form-input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required placeholder="••••••••" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} />
            </div>

            {error && (
              <div style={{ background: 'rgba(255,92,92,0.1)', border: '1px solid var(--status-error)', borderRadius: 'var(--radius-md)', padding: '0.625rem 0.875rem', color: 'var(--status-error)', fontSize: '0.8rem' }}>
                {error}
              </div>
            )}

            <button type="submit" className="btn btn-primary btn-lg" disabled={login.isPending || register.isPending} style={{ width: '100%', marginTop: '0.5rem' }}>
              {(login.isPending || register.isPending)
                ? <><div className="spinner" style={{ width: 14, height: 14 }} /> {mode === 'login' ? 'Signing in…' : 'Registering…'}</>
                : mode === 'login' ? 'Sign In →' : 'Create Account →'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
