'use client';

import React from 'react';
import Link from 'next/link';
import { useAuth } from '../context/AuthContext';
import StorageManager from '../components/StorageManager';

export default function FilesPage() {
  const { user, isLoading, logout } = useAuth();

  return (
    <main
      style={{
        minHeight: '100vh',
        width: '100vw',
        display: 'flex',
        flexDirection: 'column',
        background: '#09090b',
        color: '#f4f4f6',
        margin: 0,
        padding: 0,
        boxSizing: 'border-box',
        fontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
      }}
    >
      {/* Top Header */}
      <header
        style={{
          height: '60px',
          padding: '0 1.5rem',
          background: 'rgba(18, 19, 24, 0.95)',
          backdropFilter: 'blur(16px)',
          borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexShrink: 0,
        }}
      >
        {/* Brand & Nav */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem' }}>
          <Link
            href="/"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.85rem',
              textDecoration: 'none',
              color: 'inherit',
            }}
          >
            <div
              style={{
                width: '34px',
                height: '34px',
                borderRadius: '9px',
                background: 'linear-gradient(135deg, #a855f7 0%, #6366f1 100%)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                boxShadow: '0 4px 12px rgba(168, 85, 247, 0.35)',
              }}
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="white">
                <path d="M18 4l2 4h-3l-2-4h-2l2 4h-3l-2-4H8l2 4H7L5 4H4c-1.1 0-1.99.9-1.99 2L2 18c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V4h-4z" />
              </svg>
            </div>
            <div>
              <h1 style={{ fontSize: '1.05rem', fontWeight: 700, margin: 0, letterSpacing: '-0.02em', lineHeight: 1.2 }}>
                Film Review Portal
              </h1>
              <p style={{ fontSize: '0.72rem', color: '#71717a', margin: 0 }}>
                File Storage System
              </p>
            </div>
          </Link>

          {/* Nav Links */}
          <nav style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginLeft: '1rem' }}>
            <Link
              href="/"
              style={{
                fontSize: '0.82rem',
                fontWeight: 600,
                color: '#a1a1aa',
                textDecoration: 'none',
                padding: '0.4rem 0.85rem',
                borderRadius: '6px',
                transition: 'color 0.15s ease',
              }}
              onMouseOver={(e) => (e.currentTarget.style.color = '#fff')}
              onMouseOut={(e) => (e.currentTarget.style.color = '#a1a1aa')}
            >
              Films
            </Link>
            <span
              style={{
                fontSize: '0.82rem',
                fontWeight: 600,
                color: '#fff',
                background: 'rgba(168, 85, 247, 0.15)',
                border: '1px solid rgba(168, 85, 247, 0.3)',
                padding: '0.4rem 0.85rem',
                borderRadius: '6px',
              }}
            >
              Files
            </span>
          </nav>
        </div>

        {/* User Pill or Sign In */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          {isLoading ? (
            <div
              style={{
                height: '32px',
                width: '100px',
                borderRadius: '8px',
                background: 'rgba(255, 255, 255, 0.05)',
              }}
            />
          ) : user ? (
            <div
              style={{
                background: 'rgba(255, 255, 255, 0.05)',
                border: '1px solid rgba(255, 255, 255, 0.1)',
                padding: '0.3rem 0.75rem',
                borderRadius: '100px',
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem',
                fontSize: '0.8rem',
              }}
            >
              <span style={{ color: '#e4e4e7', fontWeight: 600 }}>@{user.username}</span>
              <span
                style={{
                  fontSize: '0.68rem',
                  textTransform: 'uppercase',
                  fontWeight: 700,
                  letterSpacing: '0.04em',
                  padding: '0.12rem 0.45rem',
                  borderRadius: '100px',
                  background:
                    user.role === 'admin'
                      ? 'rgba(239, 68, 68, 0.2)'
                      : user.role === 'critic'
                      ? 'rgba(168, 85, 247, 0.25)'
                      : 'rgba(59, 130, 246, 0.2)',
                  color:
                    user.role === 'admin'
                      ? '#f87171'
                      : user.role === 'critic'
                      ? '#c084fc'
                      : '#60a5fa',
                }}
              >
                {user.role}
              </span>
              <button
                onClick={logout}
                style={{
                  background: 'transparent',
                  border: '1px solid rgba(255, 255, 255, 0.15)',
                  color: '#a1a1aa',
                  padding: '0.35rem 0.75rem',
                  borderRadius: '6px',
                  fontSize: '0.78rem',
                  cursor: 'pointer',
                  marginLeft: '0.5rem',
                  transition: 'all 0.15s ease',
                }}
                onMouseOver={(e) => (e.currentTarget.style.color = '#ffffff')}
                onMouseOut={(e) => (e.currentTarget.style.color = '#a1a1aa')}
              >
                Sign Out
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              style={{
                background: 'linear-gradient(135deg, #a855f7 0%, #6366f1 100%)',
                color: '#fff',
                padding: '0.45rem 1rem',
                borderRadius: '8px',
                fontSize: '0.82rem',
                fontWeight: 600,
                textDecoration: 'none',
              }}
            >
              Sign In
            </Link>
          )}
        </div>
      </header>

      {/* Main Full-Page Storage Content */}
      <section
        style={{
          flex: 1,
          width: '100%',
          maxWidth: '1500px',
          margin: '0 auto',
          padding: '2rem 2.5rem 3.5rem',
          boxSizing: 'border-box',
        }}
      >
        <div
          style={{
            background: '#121318',
            border: '1px solid rgba(255, 255, 255, 0.08)',
            borderRadius: '16px',
            padding: '2.25rem',
            boxShadow: '0 20px 50px rgba(0, 0, 0, 0.7)',
            width: '100%',
            boxSizing: 'border-box',
          }}
        >
          <StorageManager isModal={false} isOpen={true} />
        </div>
      </section>
    </main>
  );
}

