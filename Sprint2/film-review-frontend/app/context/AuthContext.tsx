'use client';

import React, { createContext, useContext, useState, useEffect } from 'react';
import api from '../api/client';

export interface User {
  username: string;
  role: string;
}

interface AuthContextType {
  user: User | null;
  login: (username: string, password: string) => Promise<{ success: boolean; error?: string }>;
  logout: () => void;
  isLoading: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Sync state from localStorage on startup
  useEffect(() => {
    try {
      const token = localStorage.getItem('access_token');
      const username = localStorage.getItem('username');
      const role = localStorage.getItem('role');

      if (token && username && role) {
        setUser({ username, role });
      }
    } catch {
      localStorage.clear();
    } finally {
      setIsLoading(false);
    }
  }, []);

  const login = async (username: string, password: string): Promise<{ success: boolean; error?: string }> => {
    try {
      // 1. Authenticate with axios
      const res = await api.post('/auth/login', {
        username: username.trim(),
        password,
      });

      const { access_token, refresh_token } = res.data;

      // 2. Store tokens and username directly in localStorage
      localStorage.setItem('access_token', access_token);
      localStorage.setItem('refresh_token', refresh_token);
      localStorage.setItem('username', username.trim());

      // 3. Fetch user profile to get role
      let role = 'user';
      try {
        const meRes = await api.get('/api/v1/me', {
          headers: { Authorization: `Bearer ${access_token}` },
        });
        role = (meRes.data.role || 'user').toLowerCase();
      } catch {
        role = 'user';
      }

      localStorage.setItem('role', role);
      setUser({ username: username.trim(), role });

      return { success: true };
    } catch (err: any) {
      if (
        err.response?.status === 401 ||
        err.response?.data?.detail?.toLowerCase()?.includes('credentials')
      ) {
        return { success: false, error: 'Invalid email or password.' };
      }
      const errMsg =
        err.response?.data?.detail ||
        err.response?.data?.message ||
        err.message ||
        'Invalid email or password.';
      return { success: false, error: errMsg };
    }
  };

  const logout = () => {
    const token = localStorage.getItem('access_token');
    if (token) {
      api.post('/auth/logout', {}, {
        headers: { Authorization: `Bearer ${token}` },
      }).catch(() => {});
    }

    // Clear localStorage
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('username');
    localStorage.removeItem('role');

    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, login, logout, isLoading }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
