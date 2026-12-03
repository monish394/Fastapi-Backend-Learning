'use client';

import React from 'react';
import Link from 'next/link';

export default function NotFound() {
  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        background: '#09090b',
        color: '#f4f4f6',
        fontFamily: 'system-ui, sans-serif',
      }}
    >
      <h2 style={{ fontSize: '2rem', fontWeight: 700, marginBottom: '1rem' }}>
        404 - Page Not Found
      </h2>
      <p style={{ color: '#a1a1aa', marginBottom: '1.5rem' }}>
        The page you are looking for does not exist.
      </p>
      <Link
        href="/"
        style={{
          background: 'linear-gradient(135deg, #a855f7 0%, #6366f1 100%)',
          color: '#fff',
          padding: '0.5rem 1.25rem',
          borderRadius: '8px',
          textDecoration: 'none',
          fontWeight: 600,
        }}
      >
        Return Home
      </Link>
    </div>
  );
}

