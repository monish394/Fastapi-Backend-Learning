'use client';

import React, { useState, useEffect, useCallback } from 'react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { parsePaginatedResponse, parseApiResponse, parseApiError } from '@monish394/api-response-utils';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import ReviewModal from '../../components/ReviewModal';

interface FilmDetails {
  id: string;
  title: string;
  release_year: number;
  genre: string;
  director: string;
  hero: string;
  review_count: number;
  average_rating: number | null;
  years_ago?: number;
}

interface ReviewItem {
  id: string;
  film_id: string;
  rating: number;
  review_body: string;
  reviewer_name: string;
  submission_timestamp: string;
}

interface PaginatedReviewsResponse {
  items: ReviewItem[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export default function FilmDetailPage() {
  const params = useParams();
  const filmId = params?.id as string;

  const { user } = useAuth();

  const [film, setFilm] = useState<FilmDetails | null>(null);
  const [reviews, setReviews] = useState<ReviewItem[]>([]);
  const [totalReviews, setTotalReviews] = useState(0);
  const [averageRating, setAverageRating] = useState<number | null>(null);

  const [isLoadingFilm, setIsLoadingFilm] = useState(true);
  const [isLoadingReviews, setIsLoadingReviews] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Review filters & pagination (First 3 only shown per page)
  const [ratingFilter, setRatingFilter] = useState<'all' | 'high' | 'mid' | 'low'>('all');
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [isReviewModalOpen, setIsReviewModalOpen] = useState(false);

  // Fetch Film Details
  const fetchFilmDetails = useCallback(async () => {
    if (!filmId) return;
    try {
      setIsLoadingFilm(true);
      setError(null);
      const res = await api.get(`/films/${filmId}`);
      const filmData = parseApiResponse<FilmDetails>(res);
      console.log('✨ [@monish394/api-response-utils] parseApiResponse(/films/:id):', filmData);
      setFilm(filmData);
      if (filmData && filmData.average_rating !== undefined) {
        setAverageRating(filmData.average_rating);
      }
    } catch (err: any) {
      console.error('Failed to load film:', err);
      const errMsg = parseApiError(err);
      console.log('⚡ [@monish394/api-response-utils] parseApiError(/films/:id):', errMsg);
      setError(errMsg || 'Film could not be found or loaded.');
    } finally {
      setIsLoadingFilm(false);
    }
  }, [filmId]);

  // Fetch Reviews using backend endpoint: GET /api/v1/films/{film_id}/reviews (3 items per page)
  const fetchReviews = useCallback(async () => {
    if (!filmId) return;
    try {
      setIsLoadingReviews(true);

      let minRating: number | undefined = undefined;
      let maxRating: number | undefined = undefined;

      if (ratingFilter === 'high') {
        minRating = 8;
        maxRating = 10;
      } else if (ratingFilter === 'mid') {
        minRating = 5;
        maxRating = 7;
      } else if (ratingFilter === 'low') {
        minRating = 1;
        maxRating = 4;
      }

      const paramsQuery: Record<string, any> = {
        page: currentPage,
        page_size: 3, // Show first 3 reviews only per page
      };

      if (minRating !== undefined) paramsQuery.min_rating = minRating;
      if (maxRating !== undefined) paramsQuery.max_rating = maxRating;

      const res = await api.get<PaginatedReviewsResponse>(`/films/${filmId}/reviews`, {
        params: paramsQuery,
      });

      const paginated = parsePaginatedResponse<ReviewItem>(res);
      console.log('✨ [@monish394/api-response-utils] parsePaginatedResponse(/films/:id/reviews):', paginated);
      setReviews(paginated.items);
      setTotalReviews(paginated.total);
      setTotalPages(Math.max(1, Math.ceil(paginated.total / 3)));
    } catch (err: any) {
      console.error('Failed to load reviews:', err);
      const errMsg = parseApiError(err);
      console.log('⚡ [@monish394/api-response-utils] parseApiError(/films/:id/reviews):', errMsg);
    } finally {
      setIsLoadingReviews(false);
    }
  }, [filmId, ratingFilter, currentPage]);

  // Fetch live average rating endpoint: GET /api/v1/films/{film_id}/average-rating
  const fetchLiveAverageRating = useCallback(async () => {
    if (!filmId) return;
    try {
      const res = await api.get(`/films/${filmId}/average-rating`);
      if (res.data && res.data.average_rating !== undefined) {
        setAverageRating(res.data.average_rating);
      }
    } catch (err) {
      // Non-fatal, fallback to film.average_rating
    }
  }, [filmId]);

  useEffect(() => {
    fetchFilmDetails();
    fetchLiveAverageRating();
  }, [fetchFilmDetails, fetchLiveAverageRating]);

  useEffect(() => {
    fetchReviews();
  }, [fetchReviews]);

  const getRatingBadgeColor = (val: number) => {
    if (val >= 8) return { bg: 'rgba(52, 211, 153, 0.15)', text: '#34d399', border: 'rgba(52, 211, 153, 0.3)' };
    if (val >= 5) return { bg: 'rgba(251, 191, 36, 0.15)', text: '#fbbf24', border: 'rgba(251, 191, 36, 0.3)' };
    return { bg: 'rgba(248, 113, 113, 0.15)', text: '#f87171', border: 'rgba(248, 113, 113, 0.3)' };
  };

  return (
    <div
      style={{
        minHeight: '100vh',
        width: '100%',
        background: '#09090b',
        color: '#f4f4f6',
        display: 'flex',
        flexDirection: 'column',
        overflowY: 'auto',
        overflowX: 'hidden',
        fontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
      }}
    >
      {/* Top Navbar */}
      <header
        style={{
          height: '60px',
          padding: '0 2rem',
          background: 'rgba(18, 19, 24, 0.95)',
          backdropFilter: 'blur(16px)',
          borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          position: 'sticky',
          top: 0,
          zIndex: 50,
          flexShrink: 0,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <Link
            href="/"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.45rem',
              color: '#a1a1aa',
              textDecoration: 'none',
              fontSize: '0.85rem',
              fontWeight: 500,
              padding: '0.35rem 0.75rem',
              borderRadius: '8px',
              background: 'rgba(255, 255, 255, 0.04)',
              border: '1px solid rgba(255, 255, 255, 0.08)',
              transition: 'all 0.15s ease',
            }}
            onMouseOver={(e) => {
              e.currentTarget.style.color = '#fff';
              e.currentTarget.style.borderColor = 'rgba(168, 85, 247, 0.4)';
            }}
            onMouseOut={(e) => {
              e.currentTarget.style.color = '#a1a1aa';
              e.currentTarget.style.borderColor = 'rgba(255, 255, 255, 0.08)';
            }}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
              <path d="M19 12H5M12 19l-7-7 7-7" />
            </svg>
            Back to Catalog
          </Link>

          <span style={{ color: 'rgba(255, 255, 255, 0.15)' }}>/</span>

          <span style={{ fontSize: '0.85rem', color: '#71717a', maxWidth: '300px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {film?.title || 'Film Details'}
          </span>
        </div>

        {/* User Status / Login */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          {user ? (
            <span style={{ fontSize: '0.8rem', color: '#a1a1aa' }}>
              Signed in as <strong style={{ color: '#f4f4f6' }}>@{user.username}</strong>
            </span>
          ) : (
            <Link
              href="/login"
              style={{
                fontSize: '0.82rem',
                fontWeight: 600,
                color: '#c084fc',
                textDecoration: 'none',
                padding: '0.35rem 0.75rem',
                borderRadius: '6px',
                background: 'rgba(168, 85, 247, 0.1)',
                border: '1px solid rgba(168, 85, 247, 0.25)',
              }}
            >
              Sign In
            </Link>
          )}
        </div>
      </header>

      {/* Main Content Area */}
      <main style={{ flex: 1, maxWidth: '1100px', width: '100%', margin: '0 auto', padding: '2rem 1.5rem 5rem' }}>
        {/* Error State */}
        {error && (
          <div
            style={{
              padding: '2.5rem 1.5rem',
              textAlign: 'center',
              background: 'rgba(239, 68, 68, 0.08)',
              border: '1px solid rgba(239, 68, 68, 0.25)',
              borderRadius: '16px',
              marginTop: '2rem',
            }}
          >
            <h2 style={{ color: '#f87171', fontSize: '1.4rem', marginBottom: '0.5rem' }}>Film Not Found</h2>
            <p style={{ color: '#a1a1aa', fontSize: '0.9rem', marginBottom: '1.5rem' }}>{error}</p>
            <Link
              href="/"
              style={{
                display: 'inline-block',
                padding: '0.5rem 1.2rem',
                borderRadius: '8px',
                background: 'rgba(255, 255, 255, 0.1)',
                color: '#fff',
                textDecoration: 'none',
                fontSize: '0.85rem',
              }}
            >
              Return to Catalog
            </Link>
          </div>
        )}

        {/* Loading Skeleton */}
        {isLoadingFilm && !error && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
            <div
              style={{
                height: '240px',
                borderRadius: '20px',
                background: 'rgba(255, 255, 255, 0.03)',
                border: '1px solid rgba(255, 255, 255, 0.06)',
                animation: 'pulse 1.5s infinite',
              }}
            />
            <div
              style={{
                height: '350px',
                borderRadius: '20px',
                background: 'rgba(255, 255, 255, 0.02)',
                border: '1px solid rgba(255, 255, 255, 0.04)',
              }}
            />
          </div>
        )}

        {/* Film Header Banner */}
        {!isLoadingFilm && film && (
          <>
            <section
              style={{
                position: 'relative',
                borderRadius: '24px',
                padding: '2.5rem',
                background: 'linear-gradient(135deg, rgba(26, 27, 36, 0.8) 0%, rgba(18, 19, 25, 0.9) 100%)',
                border: '1px solid rgba(255, 255, 255, 0.1)',
                backdropFilter: 'blur(20px)',
                boxShadow: '0 20px 50px rgba(0, 0, 0, 0.6), 0 0 30px rgba(168, 85, 247, 0.1)',
                display: 'flex',
                flexDirection: 'column',
                gap: '1.75rem',
                overflow: 'hidden',
                marginBottom: '2.5rem',
              }}
            >
              {/* Background Ambient Glow */}
              <div
                style={{
                  position: 'absolute',
                  top: '-40%',
                  right: '-10%',
                  width: '320px',
                  height: '320px',
                  borderRadius: '50%',
                  background: 'radial-gradient(circle, rgba(168, 85, 247, 0.18) 0%, transparent 70%)',
                  pointerEvents: 'none',
                }}
              />

              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1.5rem' }}>
                <div style={{ flex: 1, minWidth: '280px' }}>
                  {/* Genre and Year Badges */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', marginBottom: '0.85rem', flexWrap: 'wrap' }}>
                    <span
                      style={{
                        padding: '0.28rem 0.75rem',
                        borderRadius: '9999px',
                        background: 'linear-gradient(135deg, rgba(168, 85, 247, 0.25) 0%, rgba(99, 102, 241, 0.25) 100%)',
                        border: '1px solid rgba(168, 85, 247, 0.4)',
                        color: '#d8b4fe',
                        fontSize: '0.78rem',
                        fontWeight: 600,
                        letterSpacing: '0.03em',
                      }}
                    >
                      {film.genre}
                    </span>
                    <span
                      style={{
                        padding: '0.28rem 0.65rem',
                        borderRadius: '9999px',
                        background: 'rgba(255, 255, 255, 0.05)',
                        border: '1px solid rgba(255, 255, 255, 0.1)',
                        color: '#a1a1aa',
                        fontSize: '0.78rem',
                        fontWeight: 500,
                      }}
                    >
                      {film.release_year}
                    </span>
                    {film.years_ago !== undefined && (
                      <span
                        style={{
                          color: '#71717a',
                          fontSize: '0.75rem',
                        }}
                      >
                        ({film.years_ago === 0 ? 'Released this year' : `${film.years_ago} years ago`})
                      </span>
                    )}
                  </div>

                  {/* Title */}
                  <h1
                    style={{
                      fontSize: '2.5rem',
                      fontWeight: 800,
                      margin: 0,
                      lineHeight: 1.15,
                      letterSpacing: '-0.03em',
                      background: 'linear-gradient(135deg, #ffffff 0%, #d4d4d8 100%)',
                      WebkitBackgroundClip: 'text',
                      WebkitTextFillColor: 'transparent',
                    }}
                  >
                    {film.title}
                  </h1>

                  {/* Director & Cast */}
                  <div style={{ display: 'flex', gap: '2rem', marginTop: '1.25rem', flexWrap: 'wrap' }}>
                    {film.director && (
                      <div>
                        <div style={{ fontSize: '0.72rem', color: '#71717a', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '0.2rem' }}>
                          Director
                        </div>
                        <div style={{ fontSize: '0.95rem', fontWeight: 600, color: '#e4e4e7' }}>{film.director}</div>
                      </div>
                    )}
                    {film.hero && film.hero !== 'Unknown' && (
                      <div>
                        <div style={{ fontSize: '0.72rem', color: '#71717a', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '0.2rem' }}>
                          Lead Star
                        </div>
                        <div style={{ fontSize: '0.95rem', fontWeight: 600, color: '#e4e4e7' }}>{film.hero}</div>
                      </div>
                    )}
                  </div>
                </div>

                {/* Rating Card */}
                <div
                  style={{
                    background: 'rgba(0, 0, 0, 0.35)',
                    border: '1px solid rgba(255, 255, 255, 0.1)',
                    borderRadius: '18px',
                    padding: '1.35rem 1.65rem',
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: 'center',
                    justifyContent: 'center',
                    minWidth: '150px',
                    backdropFilter: 'blur(10px)',
                  }}
                >
                  <div style={{ fontSize: '0.72rem', color: '#a1a1aa', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '0.4rem' }}>
                    Average Rating
                  </div>
                  <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.3rem' }}>
                    <span style={{ color: '#fbbf24', fontSize: '1.6rem' }}>★</span>
                    <span style={{ fontSize: '2.1rem', fontWeight: 800, color: '#fef08a' }}>
                      {averageRating !== null && averageRating !== undefined ? Number(averageRating).toFixed(1) : '—'}
                    </span>
                    <span style={{ color: '#71717a', fontSize: '0.9rem' }}>/10</span>
                  </div>
                  <div style={{ fontSize: '0.76rem', color: '#9da3af', marginTop: '0.35rem' }}>
                    {totalReviews} {totalReviews === 1 ? 'verified review' : 'verified reviews'}
                  </div>
                </div>
              </div>
            </section>

            {/* Reviews Section */}
            <section>
              {/* Header & Controls */}
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  gap: '1rem',
                  marginBottom: '1.5rem',
                }}
              >
                <div>
                  <h2 style={{ fontSize: '1.45rem', fontWeight: 700, margin: '0 0 0.25rem', color: '#fff' }}>
                    Audience & Critic Reviews
                  </h2>
                  <p style={{ fontSize: '0.82rem', color: '#71717a', margin: 0 }}>
                    Showing verified reviews (3 per page)
                  </p>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                  {/* Rating Filter Tabs */}
                  <div style={{ display: 'flex', gap: '0.4rem', background: 'rgba(255, 255, 255, 0.04)', padding: '0.25rem', borderRadius: '10px', border: '1px solid rgba(255, 255, 255, 0.08)' }}>
                    {[
                      { key: 'all', label: 'All' },
                      { key: 'high', label: '★ 8-10' },
                      { key: 'mid', label: '★ 5-7' },
                      { key: 'low', label: '★ 1-4' },
                    ].map((tab) => (
                      <button
                        key={tab.key}
                        onClick={() => {
                          setRatingFilter(tab.key as any);
                          setCurrentPage(1);
                        }}
                        style={{
                          padding: '0.35rem 0.8rem',
                          fontSize: '0.78rem',
                          fontWeight: 600,
                          border: 'none',
                          borderRadius: '7px',
                          cursor: 'pointer',
                          background: ratingFilter === tab.key ? 'linear-gradient(135deg, #a855f7 0%, #6366f1 100%)' : 'transparent',
                          color: ratingFilter === tab.key ? '#fff' : '#a1a1aa',
                          transition: 'all 0.15s ease',
                        }}
                      >
                        {tab.label}
                      </button>
                    ))}
                  </div>

                  {/* + Write Review Button */}
                  <button
                    onClick={() => setIsReviewModalOpen(true)}
                    style={{
                      background: 'linear-gradient(135deg, #a855f7 0%, #6366f1 100%)',
                      border: 'none',
                      color: '#ffffff',
                      padding: '0.45rem 1rem',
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
                    Write Review
                  </button>
                </div>
              </div>

              {/* Review List */}
              {isLoadingReviews ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                  {[1, 2, 3].map((n) => (
                    <div
                      key={n}
                      style={{
                        height: '110px',
                        borderRadius: '16px',
                        background: 'rgba(255, 255, 255, 0.02)',
                        border: '1px solid rgba(255, 255, 255, 0.05)',
                        animation: 'pulse 1.5s infinite',
                      }}
                    />
                  ))}
                </div>
              ) : reviews.length === 0 ? (
                /* Empty Reviews State */
                <div
                  style={{
                    padding: '3.5rem 1.5rem',
                    textAlign: 'center',
                    background: 'rgba(22, 23, 29, 0.5)',
                    borderRadius: '20px',
                    border: '1px dashed rgba(255, 255, 255, 0.1)',
                  }}
                >
                  <div
                    style={{
                      width: '48px',
                      height: '48px',
                      borderRadius: '12px',
                      background: 'rgba(168, 85, 247, 0.1)',
                      color: '#c084fc',
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      marginBottom: '1rem',
                    }}
                  >
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
                    </svg>
                  </div>
                  <h3 style={{ fontSize: '1.15rem', fontWeight: 600, color: '#fff', margin: '0 0 0.4rem' }}>
                    No reviews found
                  </h3>
                  <p style={{ fontSize: '0.85rem', color: '#71717a', maxWidth: '380px', margin: '0 auto' }}>
                    {ratingFilter !== 'all'
                      ? 'No reviews match this specific rating filter. Try selecting "All".'
                      : 'No reviews submitted for this film yet.'}
                  </p>
                </div>
              ) : (
                /* List of Reviews (First 3 only) */
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                  {reviews.map((rev) => {
                    const badge = getRatingBadgeColor(rev.rating);
                    const formattedDate = rev.submission_timestamp
                      ? new Date(rev.submission_timestamp).toLocaleDateString(undefined, {
                          year: 'numeric',
                          month: 'short',
                          day: 'numeric',
                        })
                      : 'Recently';

                    return (
                      <article
                        key={rev.id}
                        style={{
                          background: 'rgba(22, 23, 29, 0.75)',
                          border: '1px solid rgba(255, 255, 255, 0.08)',
                          borderRadius: '16px',
                          padding: '1.4rem 1.6rem',
                          backdropFilter: 'blur(12px)',
                          transition: 'border-color 0.2s ease, transform 0.2s ease',
                        }}
                        onMouseOver={(e) => {
                          e.currentTarget.style.borderColor = 'rgba(168, 85, 247, 0.3)';
                          e.currentTarget.style.transform = 'translateY(-2px)';
                        }}
                        onMouseOut={(e) => {
                          e.currentTarget.style.borderColor = 'rgba(255, 255, 255, 0.08)';
                          e.currentTarget.style.transform = 'translateY(0)';
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.85rem' }}>
                          {/* Reviewer Avatar and Name */}
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                            <div
                              style={{
                                width: '38px',
                                height: '38px',
                                borderRadius: '10px',
                                background: 'linear-gradient(135deg, #3b82f6 0%, #8b5cf6 100%)',
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'center',
                                fontWeight: 700,
                                fontSize: '0.9rem',
                                color: '#fff',
                                textTransform: 'uppercase',
                              }}
                            >
                              {(rev.reviewer_name || 'U').charAt(0)}
                            </div>
                            <div>
                              <div style={{ fontSize: '0.9rem', fontWeight: 600, color: '#f4f4f6' }}>
                                {rev.reviewer_name || 'Anonymous Critic'}
                              </div>
                              <div style={{ fontSize: '0.74rem', color: '#71717a' }}>{formattedDate}</div>
                            </div>
                          </div>

                          {/* Rating Pill */}
                          <div
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '0.35rem',
                              padding: '0.3rem 0.65rem',
                              borderRadius: '8px',
                              background: badge.bg,
                              border: `1px solid ${badge.border}`,
                              color: badge.text,
                              fontSize: '0.85rem',
                              fontWeight: 700,
                            }}
                          >
                            <span>★</span>
                            <span>{rev.rating}</span>
                            <span style={{ fontSize: '0.7rem', opacity: 0.7 }}>/10</span>
                          </div>
                        </div>

                        {/* Review Body */}
                        <p style={{ margin: 0, fontSize: '0.9rem', lineHeight: 1.6, color: '#d4d4d8' }}>
                          {rev.review_body}
                        </p>
                      </article>
                    );
                  })}

                  {/* Pagination Controls */}
                  {totalPages > 1 && (
                    <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '0.75rem', marginTop: '1.5rem' }}>
                      <button
                        onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                        disabled={currentPage === 1}
                        style={{
                          padding: '0.4rem 0.85rem',
                          borderRadius: '8px',
                          background: 'rgba(255, 255, 255, 0.05)',
                          border: '1px solid rgba(255, 255, 255, 0.1)',
                          color: currentPage === 1 ? '#52525b' : '#d4d4d8',
                          cursor: currentPage === 1 ? 'not-allowed' : 'pointer',
                          fontSize: '0.82rem',
                        }}
                      >
                        Previous
                      </button>
                      <span style={{ fontSize: '0.82rem', color: '#71717a' }}>
                        Page {currentPage} of {totalPages}
                      </span>
                      <button
                        onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                        disabled={currentPage === totalPages}
                        style={{
                          padding: '0.4rem 0.85rem',
                          borderRadius: '8px',
                          background: 'rgba(255, 255, 255, 0.05)',
                          border: '1px solid rgba(255, 255, 255, 0.1)',
                          color: currentPage === totalPages ? '#52525b' : '#d4d4d8',
                          cursor: currentPage === totalPages ? 'not-allowed' : 'pointer',
                          fontSize: '0.82rem',
                        }}
                      >
                        Next
                      </button>
                    </div>
                  )}
                </div>
              )}
            </section>
          </>
        )}
      </main>

      {/* Review Modal Popup */}
      <ReviewModal
        isOpen={isReviewModalOpen}
        onClose={() => setIsReviewModalOpen(false)}
        onSuccess={() => {
          fetchReviews();
          fetchFilmDetails();
        }}
        initialFilmId={film?.id}
        initialFilmTitle={film?.title}
      />
    </div>
  );
}
