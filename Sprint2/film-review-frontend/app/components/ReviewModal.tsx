'use client';

import React, { useState, useEffect } from 'react';
import { parsePaginatedResponse, parseApiError } from '@monish394/api-response-utils';
import api from '../api/client';
import { useAuth } from '../context/AuthContext';

interface FilmItem {
  id: string;
  title: string;
  release_year: number;
  genre: string;
}

interface ReviewModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  initialFilmId?: string;
  initialFilmTitle?: string;
}

export default function ReviewModal({
  isOpen,
  onClose,
  onSuccess,
  initialFilmId,
  initialFilmTitle,
}: ReviewModalProps) {
  const { user } = useAuth();
  const [films, setFilms] = useState<FilmItem[]>([]);
  const [selectedFilmId, setSelectedFilmId] = useState(initialFilmId || '');
  const [rating, setRating] = useState<number>(9);
  const [reviewBody, setReviewBody] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [statusMsg, setStatusMsg] = useState<{
    type: 'success' | 'error';
    text: string;
    reqId?: string;
    timeMs?: string;
  } | null>(null);

  // Sync selectedFilmId when initialFilmId changes
  useEffect(() => {
    if (initialFilmId) {
      setSelectedFilmId(initialFilmId);
    }
  }, [initialFilmId]);

  // Load films with axios
  useEffect(() => {
    if (isOpen) {
      setStatusMsg(null);
      if (initialFilmId) {
        setSelectedFilmId(initialFilmId);
      }
      api
        .get('/films')
        .then((res) => {
          const paginated = parsePaginatedResponse<FilmItem>(res);
          console.log('✨ [@monish394/api-response-utils] parsePaginatedResponse(/films):', paginated);
          const items = paginated.items || [];
          setFilms(items);
          if (items.length > 0 && !selectedFilmId && !initialFilmId) {
            setSelectedFilmId(items[0].id);
          }
        })
        .catch(async (err) => {
          // If 401, refresh access token and retry the exact same request
          if (err.response?.status === 401) {
            const refreshToken = localStorage.getItem('refresh_token');
            if (refreshToken) {
              try {
                const refreshRes = await api.post('/auth/refresh', {
                  refresh_token: refreshToken,
                });
                const newAccessToken = refreshRes.data.access_token;
                localStorage.setItem('access_token', newAccessToken);

                // Retry fetching films with renewed access token
                const retryRes = await api.get('/films', {
                  headers: { Authorization: `Bearer ${newAccessToken}` },
                });
                const retryPaginated = parsePaginatedResponse<FilmItem>(retryRes);
                const items = retryPaginated.items || [];
                setFilms(items);
                if (items.length > 0 && !selectedFilmId) {
                  setSelectedFilmId(items[0].id);
                }
                return;
              } catch (refreshErr) {
                console.error('Failed to refresh token on /films:', refreshErr);
              }
            }
          }
          console.error('Failed to load films:', err);
        });
    }
  }, [isOpen]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    if (isOpen) {
      window.addEventListener('keydown', handleKeyDown);
    }
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!selectedFilmId) {
      setStatusMsg({ type: 'error', text: 'Please select a film' });
      return;
    }

    if (reviewBody.trim().length < 50) {
      setStatusMsg({
        type: 'error',
        text: `Review must be at least 50 characters (currently ${reviewBody.trim().length})`,
      });
      return;
    }

    setIsSubmitting(true);
    setStatusMsg(null);

    // Pass token directly from localStorage
    const token = localStorage.getItem('access_token');
    if (!token) {
      setStatusMsg({ type: 'error', text: 'Missing access token in localStorage. Please sign in.' });
      setIsSubmitting(false);
      return;
    }

    try {
      const res = await api.post(
        `/films/${selectedFilmId}/reviews`,
        {
          rating: Number(rating),
          review_body: reviewBody.trim(),
        },
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      const reqId = res.headers['x-request-id'];
      const timeMs = res.headers['x-process-time-ms'];

      setStatusMsg({
        type: 'success',
        text: 'Review saved! Background task recalculated film statistics.',
        reqId,
        timeMs,
      });

      setTimeout(() => {
        setReviewBody('');
        onSuccess();
        onClose();
      }, 1200);
    } catch (err: any) {
      // If 401 (Access token expired), attempt automatic token refresh
      if (err.response?.status === 401) {
        const refreshToken = localStorage.getItem('refresh_token');
        if (refreshToken) {
          try {
            // Request new access token using refresh_token
            const refreshRes = await api.post('/auth/refresh', {
              refresh_token: refreshToken,
            });

            const newAccessToken = refreshRes.data.access_token;
            const newRefreshToken = refreshRes.data.refresh_token;

            localStorage.setItem('access_token', newAccessToken);
            if (newRefreshToken) {
              localStorage.setItem('refresh_token', newRefreshToken);
            }

            // Retry the same review submission with the new access token
            const retryRes = await api.post(
              `/films/${selectedFilmId}/reviews`,
              {
                rating: Number(rating),
                review_body: reviewBody.trim(),
              },
              {
                headers: {
                  Authorization: `Bearer ${newAccessToken}`,
                },
              }
            );

            const reqId = retryRes.headers['x-request-id'];
            const timeMs = retryRes.headers['x-process-time-ms'];

            setStatusMsg({
              type: 'success',
              text: 'Review saved! (Session renewed automatically)',
              reqId,
              timeMs,
            });

            setTimeout(() => {
              setReviewBody('');
              onSuccess();
              onClose();
            }, 1200);
            return;
          } catch (refreshErr) {
            // Both access and refresh tokens have expired
            localStorage.removeItem('access_token');
            localStorage.removeItem('refresh_token');
            setStatusMsg({
              type: 'error',
              text: 'Session expired. Please sign in again.',
            });
            return;
          }
        }
      }

      const errMsg = parseApiError(err);
      console.log(' [@monish394/api-response-utils] parseApiError() review error message:', errMsg);
      setStatusMsg({
        type: 'error',
        text: errMsg,
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  const isFormValid = reviewBody.trim().length >= 50 && !!selectedFilmId;

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 9999,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: 'rgba(0, 0, 0, 0.75)',
        backdropFilter: 'blur(8px)',
      }}
      onClick={onClose}
    >
      <div
        style={{
          width: '100%',
          maxWidth: '520px',
          background: '#121318',
          border: '1px solid rgba(255, 255, 255, 0.12)',
          borderRadius: '16px',
          padding: '1.75rem',
          boxShadow: '0 25px 60px rgba(0, 0, 0, 0.9)',
          color: '#f4f4f6',
        }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Modal Header */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.25rem' }}>
          <div>
            <h3 style={{ margin: 0, fontSize: '1.15rem', fontWeight: 700 }}>Write a Review</h3>
            <span style={{ fontSize: '0.75rem', color: '#a1a1aa' }}>
              Logged in as @{user?.username} ({user?.role?.toUpperCase()})
            </span>
          </div>
          <button
            onClick={onClose}
            style={{
              background: 'rgba(255, 255, 255, 0.05)',
              border: 'none',
              color: '#a1a1aa',
              width: '28px',
              height: '28px',
              borderRadius: '6px',
              cursor: 'pointer',
            }}
          >
            ✕
          </button>
        </div>

        {/* Modal Form */}
        <form onSubmit={handleSubmit}>
          {/* Film Select */}
          <div style={{ marginBottom: '1rem' }}>
            <label style={{ display: 'block', fontSize: '0.8rem', color: '#d4d4d8', marginBottom: '0.35rem' }}>
              Film
            </label>
            <select
              value={selectedFilmId}
              onChange={(e) => setSelectedFilmId(e.target.value)}
              style={{
                width: '100%',
                background: '#09090b',
                border: '1px solid rgba(255, 255, 255, 0.15)',
                borderRadius: '8px',
                color: '#fff',
                padding: '0.6rem 0.8rem',
                fontSize: '0.88rem',
                outline: 'none',
              }}
            >
              {films.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.title} ({f.release_year}) · {f.genre}
                </option>
              ))}
            </select>
          </div>

          {/* Rating Slider */}
          <div style={{ marginBottom: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.35rem' }}>
              <label style={{ fontSize: '0.8rem', color: '#d4d4d8' }}>Rating</label>
              <span style={{ fontSize: '0.88rem', fontWeight: 700, color: '#fbbf24' }}>
                ★ {rating} / 10
              </span>
            </div>
            <input
              type="range"
              min="1"
              max="10"
              step="1"
              value={rating}
              onChange={(e) => setRating(Number(e.target.value))}
              style={{ width: '100%', accentColor: '#a855f7', cursor: 'pointer' }}
            />
          </div>

          {/* Review Text */}
          <div style={{ marginBottom: '1.25rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.35rem' }}>
              <label style={{ fontSize: '0.8rem', color: '#d4d4d8' }}>Review Body</label>
              <span
                style={{
                  fontSize: '0.75rem',
                  color: reviewBody.trim().length >= 50 ? '#34d399' : '#f87171',
                }}
              >
                {reviewBody.trim().length} / 50 characters
              </span>
            </div>
            <textarea
              rows={4}
              placeholder="Write your review here (minimum 50 characters)..."
              value={reviewBody}
              onChange={(e) => setReviewBody(e.target.value)}
              style={{
                width: '100%',
                background: '#09090b',
                border: `1px solid ${
                  reviewBody.trim().length >= 50 ? 'rgba(52, 211, 153, 0.4)' : 'rgba(255, 255, 255, 0.15)'
                }`,
                borderRadius: '8px',
                color: '#fff',
                padding: '0.65rem 0.8rem',
                fontSize: '0.85rem',
                outline: 'none',
                boxSizing: 'border-box',
                resize: 'none',
              }}
            />
          </div>

          {/* Status Alert */}
          {statusMsg && (
            <div
              style={{
                marginBottom: '1rem',
                padding: '0.6rem 0.8rem',
                borderRadius: '8px',
                fontSize: '0.8rem',
                background: statusMsg.type === 'success' ? 'rgba(16, 185, 129, 0.15)' : 'rgba(239, 68, 68, 0.15)',
                border: `1px solid ${
                  statusMsg.type === 'success' ? 'rgba(16, 185, 129, 0.3)' : 'rgba(239, 68, 68, 0.3)'
                }`,
                color: statusMsg.type === 'success' ? '#6ee7b7' : '#fca5a5',
              }}
            >
              <div>{statusMsg.text}</div>
              {statusMsg.timeMs && (
                <div style={{ fontSize: '0.72rem', color: '#a1a1aa', marginTop: '0.2rem' }}>
                  Response Time: {statusMsg.timeMs}ms | Req-ID: {statusMsg.reqId?.slice(0, 8)}...
                </div>
              )}
            </div>
          )}

          {/* Modal Actions */}
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.65rem' }}>
            <button
              type="button"
              onClick={onClose}
              style={{
                background: 'rgba(255, 255, 255, 0.05)',
                border: '1px solid rgba(255, 255, 255, 0.1)',
                color: '#a1a1aa',
                padding: '0.55rem 1.1rem',
                borderRadius: '8px',
                fontSize: '0.82rem',
                cursor: 'pointer',
              }}
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={!isFormValid || isSubmitting}
              style={{
                background: isFormValid
                  ? 'linear-gradient(135deg, #a855f7, #6366f1)'
                  : 'rgba(255, 255, 255, 0.08)',
                color: isFormValid ? '#fff' : '#71717a',
                border: 'none',
                padding: '0.55rem 1.4rem',
                borderRadius: '8px',
                fontSize: '0.82rem',
                fontWeight: 600,
                cursor: isFormValid ? 'pointer' : 'not-allowed',
              }}
            >
              {isSubmitting ? 'Submitting...' : 'Submit Review'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
