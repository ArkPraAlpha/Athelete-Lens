import React, { useState } from 'react';
import { api } from './api/client';
import { DashboardPage } from './pages/DashboardPage';
import { LandingPage } from './pages/LandingPage';

export default function App() {
  const [view, setView] = useState<'landing' | 'login' | 'dashboard'>('landing');
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('coach@athletelens.local');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('coach123');
  const [coachName, setCoachName] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res =
        authMode === 'login'
          ? await api.login(email, password)
          : await api.register(email, fullName || 'New Coach', password);
      setCoachName(res.full_name);
      setView('dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.');
    }
  };

  if (view === 'landing') {
    return <LandingPage onLaunchApp={() => setView(coachName ? 'dashboard' : 'login')} />;
  }

  if (view === 'dashboard' && coachName) {
    return <DashboardPage coachName={coachName} onBackHome={() => setView('landing')} />;
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#FAF8F3] p-4">
      <div className="w-full max-w-sm space-y-4">
        <button
          onClick={() => setView('landing')}
          className="text-xs font-bold text-[#0C3B2E] hover:text-[#6D9773]"
        >
          ← Back to AthleteLens AI Overview
        </button>

        <form
          onSubmit={handleSubmit}
          className="bg-white rounded-3xl border-2 border-[#0C3B2E]/15 p-6 shadow-sm space-y-4 animate-slide-up"
        >
          <div className="flex items-center justify-between">
            <div>
              <h1 className="font-federant text-2xl text-[#0C3B2E]">
                {authMode === 'login' ? 'Coach Sign In' : 'Create Coach Account'}
              </h1>
              <p className="text-xs text-[#6D9773] font-semibold mt-0.5">
                AthleteLens AI • CMJ Pilot v0.1
              </p>
            </div>
          </div>

          <div className="grid grid-cols-2 rounded-xl bg-[#FAF8F3] p-1 border border-[#0C3B2E]/10 text-xs font-bold">
            <button
              type="button"
              onClick={() => setAuthMode('login')}
              className={`py-1.5 rounded-lg ${authMode === 'login' ? 'bg-[#0C3B2E] text-[#FFBA00]' : 'text-[#0C3B2E]/70'}`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setAuthMode('register');
                setEmail('');
                setPassword('');
              }}
              className={`py-1.5 rounded-lg ${authMode === 'register' ? 'bg-[#0C3B2E] text-[#FFBA00]' : 'text-[#0C3B2E]/70'}`}
            >
              Register
            </button>
          </div>

          {authMode === 'register' && (
            <label className="block text-sm">
              <span className="text-xs font-bold text-[#0C3B2E]">Full Name</span>
              <input
                required
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Coach Name"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:border-[#6D9773]"
              />
            </label>
          )}

          <label className="block text-sm">
            <span className="text-xs font-bold text-[#0C3B2E]">Email</span>
            <input
              required
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:border-[#6D9773]"
            />
          </label>

          <label className="block text-sm">
            <span className="text-xs font-bold text-[#0C3B2E]">Password</span>
            <input
              required
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:border-[#6D9773]"
            />
          </label>

          {error && <p className="text-xs text-rose-600 font-medium">{error}</p>}

          <button
            type="submit"
            className="w-full py-2.5 rounded-xl bg-[#0C3B2E] text-[#FFBA00] text-sm font-bold hover:bg-[#6D9773] hover:text-white transition-colors"
          >
            {authMode === 'login' ? 'Sign In to Workspace' : 'Create Account & Enter'}
          </button>

          {authMode === 'login' && (
            <p className="text-[11px] text-[#0C3B2E]/60 text-center">
              Demo credentials: coach@athletelens.local / coach123
            </p>
          )}
        </form>
      </div>
    </div>
  );
}
