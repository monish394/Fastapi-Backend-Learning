'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useAuth } from './context/AuthContext';
import ReviewModal from './components/ReviewModal';

const API_BASE = 'http://localhost:8000';

export default function HomePage() {
  const { user, logout } = useAuth();

  // Create Review popup modal state
  const [isReviewModalOpen, setIsReviewModalOpen] = useState(false);

  // Iframe reload key to refresh film list after review submission
  const [iframeKey, setIframeKey] = useState(1);
  const apiUiUrl = `${API_BASE}/ui/films`;

  return (
    <main
      style={{
        minHeight: '100vh',
        display: 'flex',
        flexDirection: 'column',
        background: '#09090b',
        color: '#f4f4f6',
        fontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
      }}
    >
      {/* Top Header matching Files page */}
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
        {/* Brand & Simple Navigation */}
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
                Live Film Catalogue
              </p>
            </div>
          </Link>

          {/* Simple Nav Links matching Files page */}
          <nav style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginLeft: '1rem' }}>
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
              Films
            </span>
            <Link
              href="/files"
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
              Files
            </Link>
          </nav>
        </div>

        {/* Right side: + Create Review Button & User Profile / Login */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
          {/* Create Review button with popup modal */}
          <button
            onClick={() => setIsReviewModalOpen(true)}
            style={{
              background: 'linear-gradient(135deg, #a855f7 0%, #6366f1 100%)',
              border: 'none',
              color: '#ffffff',
              padding: '0.42rem 0.95rem',
              borderRadius: '8px',
              fontSize: '0.82rem',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              boxShadow: '0 2px 10px rgba(168, 85, 247, 0.35)',
              transition: 'transform 0.15s ease',
            }}
            onMouseOver={(e) => (e.currentTarget.style.transform = 'translateY(-1px)')}
            onMouseOut={(e) => (e.currentTarget.style.transform = 'translateY(0)')}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
              <line x1="12" y1="5" x2="12" y2="19" />
              <line x1="5" y1="12" x2="19" y2="12" />
            </svg>
            Create Review
          </button>

          {/* User Status / Login */}
          {user ? (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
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
              </div>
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

      {/* Live HTMX Film Catalog Section */}
      <section style={{ flex: 1, padding: '1rem 1.75rem', display: 'flex', flexDirection: 'column' }}>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            marginBottom: '0.5rem',
          }}
        >
          <span style={{ fontSize: '0.78rem', color: '#71717a' }}>
            Live HTMX Film List (Embedded via FastAPI /ui/films)
          </span>
          <button
            onClick={() => setIframeKey((k) => k + 1)}
            style={{
              background: 'transparent',
              border: '1px solid rgba(255, 255, 255, 0.1)',
              color: '#a1a1aa',
              padding: '0.2rem 0.6rem',
              borderRadius: '6px',
              fontSize: '0.75rem',
              cursor: 'pointer',
            }}
          >
            ↻ Refresh Film List
          </button>
        </div>

        <iframe
          key={iframeKey}
          src={apiUiUrl}
          title="FastAPI Film Search UI"
          style={{
            width: '100%',
            height: 'calc(100vh - 120px)',
            border: '1px solid rgba(255, 255, 255, 0.08)',
            borderRadius: '16px',
            backgroundColor: '#09090b',
            boxShadow: '0 20px 40px -15px rgba(0, 0, 0, 0.7)',
            transition: 'height 0.2s ease',
          }}
        />
      </section>

      {/* Create Review Popup Modal */}
      <ReviewModal
        isOpen={isReviewModalOpen}
        onClose={() => setIsReviewModalOpen(false)}
        onSuccess={() => {
          setIframeKey((k) => k + 1);
        }}
      />
    </main>
  );
}
