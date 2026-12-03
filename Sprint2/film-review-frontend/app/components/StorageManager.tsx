'use client';

import React, { useState, useEffect, useRef } from 'react';
import { parseApiResponse, parseApiError } from '@monish394/api-response-utils';
import api, { API_BASE } from '../api/client';

export interface StorageFile {
  file_id: string;
  key: string;
  filename: string;
  size: number;
  last_modified?: string | null;
}

interface StorageManagerProps {
  isOpen?: boolean;
  onClose?: () => void;
  isModal?: boolean;
}

export default function StorageManager({
  isOpen = true,
  onClose,
  isModal = false,
}: StorageManagerProps) {
  const [files, setFiles] = useState<StorageFile[]>([]);
  const [isLoadingList, setIsLoadingList] = useState(false);
  const [prefixFilter, setPrefixFilter] = useState('');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  // Delete confirmation modal state
  const [fileToDelete, setFileToDelete] = useState<StorageFile | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  // Clean non-intrusive upload & delete success toasts
  const [uploadToast, setUploadToast] = useState<{ filename: string } | null>(null);
  const [deleteToast, setDeleteToast] = useState<{ filename: string } | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);

  // Fetch file list
  const fetchFiles = async (prefix: string = prefixFilter) => {
    setIsLoadingList(true);
    setErrorMessage(null);
    try {
      const url = prefix ? `/api/v1/files?prefix=${encodeURIComponent(prefix)}` : '/api/v1/files';
      const response = await api.get<StorageFile[]>(url);
      console.log('📡 [Network HTTP Request] GET /api/v1/files -> Status:', response.status);
      console.log('📦 [Raw Response Body from Network]:', response.data);
      const rawList = parseApiResponse<StorageFile[]>(response, []);
      console.log('✨ [@monish394/api-response-utils] parseApiResponse() unwrapped list:', rawList);
      // Deduplicate items by S3 key (or file_id) to prevent duplicate React keys
      const uniqueMap = new Map<string, StorageFile>();
      const safeList = Array.isArray(rawList) ? rawList : [];
      safeList.forEach((item) => {
        const uniqueKey = item.key || item.file_id;
        if (uniqueKey) {
          uniqueMap.set(uniqueKey, item);
        }
      });
      setFiles(Array.from(uniqueMap.values()));
    } catch (err: any) {
      console.error('Failed to load stored files:', err);
      const msg = parseApiError(err);
      setErrorMessage(msg);
    } finally {
      setIsLoadingList(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      fetchFiles();
      setErrorMessage(null);
    }
  }, [isOpen]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setSelectedFile(e.target.files[0]);
      setErrorMessage(null);
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setErrorMessage('Please select a file to upload.');
      return;
    }

    const uploadedFileName = selectedFile.name;
    setIsUploading(true);
    setErrorMessage(null);

    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
      await api.post('/api/v1/files/upload', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      setSelectedFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }

      // Show sleek floating success toast
      setUploadToast({ filename: uploadedFileName });
      setTimeout(() => setUploadToast(null), 3500);

      // Refresh file list smoothly
      await fetchFiles();
    } catch (err: any) {
      console.error('File upload error:', err);
      const msg = parseApiError(err);
      console.log('⚡ [@monish394/api-response-utils] parseApiError() upload error message:', msg);
      setErrorMessage(msg);
    } finally {
      setIsUploading(false);
    }
  };

  const confirmDelete = async () => {
    if (!fileToDelete) return;

    const deletedFileName = fileToDelete.filename || fileToDelete.file_id;
    setIsDeleting(true);
    setErrorMessage(null);

    try {
      await api.delete(`/api/v1/files/${encodeURIComponent(fileToDelete.file_id)}`);
      setFileToDelete(null);

      // Show sleek floating delete confirmation toast
      setDeleteToast({ filename: deletedFileName });
      setTimeout(() => setDeleteToast(null), 3500);

      // Refresh list smoothly
      await fetchFiles();
    } catch (err: any) {
      console.error('Failed to delete file:', err);
      const msg = parseApiError(err);
      console.log('⚡ [@monish394/api-response-utils] parseApiError() delete error message:', msg);
      setErrorMessage(msg);
    } finally {
      setIsDeleting(false);
    }
  };

  const handleCopyId = (id: string) => {
    navigator.clipboard.writeText(id);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2500);
  };

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
  };

  if (isModal && !isOpen) return null;

  const content = (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: '1.5rem',
        color: '#f4f4f6',
        fontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        width: '100%',
      }}
    >
      {/* Header */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
          paddingBottom: '1rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
          <div
            style={{
              width: '40px',
              height: '40px',
              borderRadius: '11px',
              background: 'linear-gradient(135deg, #a855f7 0%, #6366f1 100%)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              boxShadow: '0 4px 14px rgba(168, 85, 247, 0.35)',
            }}
          >
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
            </svg>
          </div>
          <div>
            <h2 style={{ fontSize: '1.3rem', fontWeight: 700, margin: 0, letterSpacing: '-0.02em' }}>
              S3 File Storage Manager
            </h2>
            <p style={{ fontSize: '0.8rem', color: '#a1a1aa', margin: '0.2rem 0 0' }}>
              Bucket: <code style={{ color: '#c084fc', fontWeight: 600 }}>film-review-storage</code> · Centralized StorageService
            </p>
          </div>
        </div>

        {isModal && onClose && (
          <button
            onClick={onClose}
            aria-label="Close modal"
            style={{
              background: 'transparent',
              border: 'none',
              color: '#a1a1aa',
              cursor: 'pointer',
              padding: '0.4rem',
              borderRadius: '6px',
              fontSize: '1.25rem',
              lineHeight: 1,
            }}
          >
            ✕
          </button>
        )}
      </div>

      {/* Error Banner */}
      {errorMessage && (
        <div
          style={{
            background: 'rgba(239, 68, 68, 0.12)',
            border: '1px solid rgba(239, 68, 68, 0.3)',
            borderRadius: '10px',
            padding: '0.85rem 1.15rem',
            color: '#f87171',
            fontSize: '0.85rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.6rem',
          }}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="12" cy="12" r="10" />
            <line x1="12" y1="8" x2="12" y2="12" />
            <line x1="12" y1="16" x2="12.01" y2="16" />
          </svg>
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Upload Form Box */}
      <form
        onSubmit={handleUpload}
        style={{
          background: 'rgba(255, 255, 255, 0.025)',
          border: '1px solid rgba(255, 255, 255, 0.08)',
          borderRadius: '14px',
          padding: '1.25rem 1.5rem',
          display: 'flex',
          flexDirection: 'column',
          gap: '1rem',
        }}
      >
        <span style={{ fontSize: '0.92rem', fontWeight: 600, color: '#e4e4e7' }}>
          Upload File to S3
        </span>

        <div style={{ display: 'flex', gap: '0.85rem', alignItems: 'center', flexWrap: 'wrap', width: '100%' }}>
          <input
            ref={fileInputRef}
            type="file"
            id="s3-file-input"
            onChange={handleFileChange}
            disabled={isUploading}
            style={{ display: 'none' }}
          />
          <label
            htmlFor="s3-file-input"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.5rem',
              padding: '0.55rem 1.1rem',
              background: 'rgba(255, 255, 255, 0.08)',
              border: '1px solid rgba(255, 255, 255, 0.16)',
              borderRadius: '8px',
              color: '#e4e4e7',
              fontSize: '0.84rem',
              fontWeight: 500,
              cursor: isUploading ? 'not-allowed' : 'pointer',
              transition: 'all 0.15s ease',
              whiteSpace: 'nowrap',
            }}
            onMouseOver={(e) => (e.currentTarget.style.background = 'rgba(255, 255, 255, 0.14)')}
            onMouseOut={(e) => (e.currentTarget.style.background = 'rgba(255, 255, 255, 0.08)')}
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48" />
            </svg>
            {selectedFile ? 'Change File' : 'Choose File'}
          </label>

          <div
            style={{
              flex: 1,
              minWidth: '220px',
              padding: '0.55rem 0.85rem',
              background: 'rgba(0, 0, 0, 0.35)',
              border: '1px solid rgba(255, 255, 255, 0.08)',
              borderRadius: '8px',
              color: selectedFile ? '#f4f4f6' : '#71717a',
              fontSize: '0.82rem',
              whiteSpace: 'nowrap',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
            }}
          >
            {selectedFile ? (
              <span>
                <strong style={{ color: '#fff' }}>{selectedFile.name}</strong> ({formatBytes(selectedFile.size)})
              </span>
            ) : (
              'No file chosen yet'
            )}
          </div>

          <button
            type="submit"
            disabled={isUploading || !selectedFile}
            style={{
              background: isUploading || !selectedFile ? '#3f3f46' : 'linear-gradient(135deg, #a855f7 0%, #6366f1 100%)',
              color: '#fff',
              border: 'none',
              padding: '0.6rem 1.4rem',
              borderRadius: '8px',
              fontSize: '0.85rem',
              fontWeight: 600,
              cursor: isUploading || !selectedFile ? 'not-allowed' : 'pointer',
              boxShadow: isUploading || !selectedFile ? 'none' : '0 3px 12px rgba(168, 85, 247, 0.35)',
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              whiteSpace: 'nowrap',
              transition: 'transform 0.15s ease, background 0.15s ease',
            }}
          >
            {isUploading ? (
              <>
                <span style={{ display: 'inline-block', animation: 'spin 1s linear infinite' }}>↻</span>
                Uploading...
              </>
            ) : (
              <>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                  <polyline points="17 8 12 3 7 8" />
                  <line x1="12" y1="3" x2="12" y2="15" />
                </svg>
                Upload File
              </>
            )}
          </button>
        </div>
      </form>

      {/* Files Section Header & Controls */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem', width: '100%' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.75rem', flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
            <span style={{ fontSize: '0.98rem', fontWeight: 600, color: '#e4e4e7' }}>
              Stored S3 Files
            </span>
            <span
              style={{
                fontSize: '0.74rem',
                fontWeight: 700,
                background: 'rgba(255, 255, 255, 0.08)',
                padding: '0.15rem 0.55rem',
                borderRadius: '100px',
                color: '#a1a1aa',
              }}
            >
              {files.length}
            </span>
            {isLoadingList && files.length > 0 && (
              <span style={{ fontSize: '0.74rem', color: '#a855f7', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                <span style={{ display: 'inline-block', animation: 'spin 1s linear infinite' }}>↻</span>
                Refreshing...
              </span>
            )}
          </div>

          {/* Prefix Search Filter */}
          <div style={{ display: 'flex', gap: '0.45rem', alignItems: 'center' }}>
            <input
              type="text"
              placeholder="Filter prefix (e.g. uploads/)"
              value={prefixFilter}
              onChange={(e) => setPrefixFilter(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  fetchFiles(prefixFilter);
                }
              }}
              style={{
                padding: '0.45rem 0.75rem',
                background: 'rgba(0, 0, 0, 0.35)',
                border: '1px solid rgba(255, 255, 255, 0.1)',
                borderRadius: '8px',
                color: '#f4f4f6',
                fontSize: '0.8rem',
                width: '210px',
              }}
            />
            <button
              onClick={() => fetchFiles(prefixFilter)}
              style={{
                background: 'rgba(255, 255, 255, 0.08)',
                border: '1px solid rgba(255, 255, 255, 0.12)',
                color: '#e4e4e7',
                padding: '0.45rem 0.85rem',
                borderRadius: '8px',
                fontSize: '0.8rem',
                cursor: 'pointer',
                fontWeight: 500,
              }}
            >
              Filter
            </button>
            <button
              onClick={() => {
                setPrefixFilter('');
                fetchFiles('');
              }}
              title="Refresh / Clear Filter"
              style={{
                background: 'transparent',
                border: '1px solid rgba(255, 255, 255, 0.1)',
                color: '#a1a1aa',
                padding: '0.45rem 0.85rem',
                borderRadius: '8px',
                fontSize: '0.8rem',
                cursor: 'pointer',
              }}
            >
              ↻ Refresh
            </button>
          </div>
        </div>

        {/* Stable Fixed-Layout Table (Prevents Any Layout Jumps/Shakes) */}
        <div
          style={{
            minHeight: '260px',
            border: '1px solid rgba(255, 255, 255, 0.08)',
            borderRadius: '12px',
            background: 'rgba(0, 0, 0, 0.25)',
            overflow: 'hidden',
            width: '100%',
          }}
        >
          {files.length === 0 && !isLoadingList ? (
            <div style={{ padding: '3.5rem 1rem', textAlign: 'center', color: '#71717a', fontSize: '0.88rem' }}>
              No files found in storage {prefixFilter ? `matching prefix "${prefixFilter}"` : ''}.
            </div>
          ) : files.length === 0 && isLoadingList ? (
            <div style={{ padding: '3.5rem 1rem', textAlign: 'center', color: '#71717a', fontSize: '0.88rem' }}>
              Loading stored files from S3...
            </div>
          ) : (
            <table
              style={{
                width: '100%',
                tableLayout: 'fixed',
                borderCollapse: 'collapse',
                textAlign: 'left',
                fontSize: '0.82rem',
                opacity: isLoadingList ? 0.75 : 1,
                transition: 'opacity 0.15s ease',
              }}
            >
              <colgroup>
                <col style={{ width: '24%' }} />
                <col style={{ width: '28%' }} />
                <col style={{ width: '10%' }} />
                <col style={{ width: '16%' }} />
                <col style={{ width: '22%' }} />
              </colgroup>
              <thead>
                <tr
                  style={{
                    background: 'rgba(255, 255, 255, 0.04)',
                    borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
                    color: '#a1a1aa',
                  }}
                >
                  <th style={{ padding: '0.8rem 1rem', fontWeight: 600 }}>File Name</th>
                  <th style={{ padding: '0.8rem 1rem', fontWeight: 600 }}>File Identifier</th>
                  <th style={{ padding: '0.8rem 1rem', fontWeight: 600 }}>Size</th>
                  <th style={{ padding: '0.8rem 1rem', fontWeight: 600 }}>Last Modified</th>
                  <th style={{ padding: '0.8rem 1.25rem', fontWeight: 600, textAlign: 'right' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {files.map((file, idx) => {
                  const downloadUrl = `${API_BASE}/api/v1/files/${encodeURIComponent(file.file_id)}?download=true`;
                  return (
                    <tr
                      key={`${file.key || file.file_id || 'file'}-${idx}`}
                      style={{
                        borderBottom: '1px solid rgba(255, 255, 255, 0.04)',
                        transition: 'background 0.15s ease',
                      }}
                      onMouseOver={(e) => (e.currentTarget.style.background = 'rgba(255, 255, 255, 0.03)')}
                      onMouseOut={(e) => (e.currentTarget.style.background = 'transparent')}
                    >
                      <td
                        style={{
                          padding: '0.8rem 1rem',
                          fontWeight: 500,
                          color: '#f4f4f6',
                          whiteSpace: 'nowrap',
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                        }}
                        title={file.filename}
                      >
                        {file.filename}
                      </td>
                      <td style={{ padding: '0.8rem 1rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                          <code
                            style={{
                              color: '#a78bfa',
                              fontSize: '0.75rem',
                              whiteSpace: 'nowrap',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              maxWidth: '190px',
                            }}
                            title={file.file_id}
                          >
                            {file.file_id}
                          </code>
                          <button
                            onClick={() => handleCopyId(file.file_id)}
                            title="Copy File Identifier"
                            style={{
                              background: 'transparent',
                              border: 'none',
                              color: copiedId === file.file_id ? '#4ade80' : '#71717a',
                              cursor: 'pointer',
                              padding: '2px 4px',
                              fontSize: '0.78rem',
                            }}
                          >
                            {copiedId === file.file_id ? '✓' : '⧉'}
                          </button>
                        </div>
                      </td>
                      <td style={{ padding: '0.8rem 1rem', color: '#a1a1aa' }}>
                        {formatBytes(file.size)}
                      </td>
                      <td style={{ padding: '0.8rem 1rem', color: '#71717a', fontSize: '0.78rem' }}>
                        {file.last_modified ? new Date(file.last_modified).toLocaleString() : '—'}
                      </td>
                      <td style={{ padding: '0.8rem 1.25rem', textAlign: 'right' }}>
                        <div style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'flex-end', gap: '0.55rem' }}>
                          {/* Direct Download Button */}
                          <a
                            href={downloadUrl}
                            download={file.filename}
                            title={`Download ${file.filename}`}
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '0.35rem',
                              background: 'rgba(99, 102, 241, 0.12)',
                              border: '1px solid rgba(99, 102, 241, 0.3)',
                              color: '#a5b4fc',
                              padding: '0.38rem 0.85rem',
                              borderRadius: '7px',
                              textDecoration: 'none',
                              fontSize: '0.78rem',
                              fontWeight: 600,
                              whiteSpace: 'nowrap',
                              transition: 'all 0.15s ease',
                            }}
                            onMouseOver={(e) => {
                              e.currentTarget.style.background = 'rgba(99, 102, 241, 0.25)';
                              e.currentTarget.style.borderColor = 'rgba(99, 102, 241, 0.55)';
                              e.currentTarget.style.color = '#fff';
                            }}
                            onMouseOut={(e) => {
                              e.currentTarget.style.background = 'rgba(99, 102, 241, 0.12)';
                              e.currentTarget.style.borderColor = 'rgba(99, 102, 241, 0.3)';
                              e.currentTarget.style.color = '#a5b4fc';
                            }}
                          >
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                              <polyline points="7 10 12 15 17 10" />
                              <line x1="12" y1="15" x2="12" y2="3" />
                            </svg>
                            Download
                          </a>

                          {/* Delete Trigger Button (Opens Confirmation Modal) */}
                          <button
                            type="button"
                            onClick={() => setFileToDelete(file)}
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '0.35rem',
                              background: 'rgba(239, 68, 68, 0.12)',
                              border: '1px solid rgba(239, 68, 68, 0.3)',
                              color: '#f87171',
                              padding: '0.38rem 0.85rem',
                              borderRadius: '7px',
                              fontSize: '0.78rem',
                              fontWeight: 600,
                              whiteSpace: 'nowrap',
                              cursor: 'pointer',
                              transition: 'all 0.15s ease',
                            }}
                            onMouseOver={(e) => {
                              e.currentTarget.style.background = 'rgba(239, 68, 68, 0.25)';
                              e.currentTarget.style.borderColor = 'rgba(239, 68, 68, 0.55)';
                              e.currentTarget.style.color = '#fff';
                            }}
                            onMouseOut={(e) => {
                              e.currentTarget.style.background = 'rgba(239, 68, 68, 0.12)';
                              e.currentTarget.style.borderColor = 'rgba(239, 68, 68, 0.3)';
                              e.currentTarget.style.color = '#f87171';
                            }}
                          >
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                              <polyline points="3 6 5 6 21 6" />
                              <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                            </svg>
                            Delete
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* Delete Confirmation Popup Modal (Replaces Browser Alert) */}
      {fileToDelete && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            zIndex: 10000,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            backgroundColor: 'rgba(0, 0, 0, 0.75)',
            backdropFilter: 'blur(8px)',
            padding: '1.5rem',
          }}
          onClick={() => !isDeleting && setFileToDelete(null)}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            style={{
              width: '100%',
              maxWidth: '460px',
              background: '#121318',
              border: '1px solid rgba(255, 255, 255, 0.12)',
              borderRadius: '16px',
              padding: '2rem 1.75rem',
              boxShadow: '0 25px 60px -15px rgba(0, 0, 0, 0.9), 0 0 30px rgba(239, 68, 68, 0.12)',
              textAlign: 'center',
              color: '#f4f4f6',
              boxSizing: 'border-box',
              animation: 'fadeIn 0.15s ease-out',
              overflowWrap: 'anywhere',
              wordBreak: 'break-word',
            }}
          >
            <div
              style={{
                width: '54px',
                height: '54px',
                borderRadius: '14px',
                background: 'rgba(239, 68, 68, 0.12)',
                border: '1px solid rgba(239, 68, 68, 0.25)',
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#f87171',
                marginBottom: '1.2rem',
              }}
            >
              <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <polyline points="3 6 5 6 21 6" />
                <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                <line x1="10" y1="11" x2="10" y2="17" />
                <line x1="14" y1="11" x2="14" y2="17" />
              </svg>
            </div>
            <h3 style={{ fontSize: '1.25rem', fontWeight: 700, margin: '0 0 0.5rem', color: '#fff' }}>
              Delete File Confirmation
            </h3>
            <p style={{ fontSize: '0.85rem', color: '#a1a1aa', margin: '0 0 1rem', lineHeight: 1.5 }}>
              Are you sure you want to permanently delete this file? This action cannot be undone.
            </p>

            {/* Contained File Details Card */}
            <div
              style={{
                background: 'rgba(255, 255, 255, 0.04)',
                border: '1px solid rgba(255, 255, 255, 0.08)',
                borderRadius: '12px',
                padding: '0.75rem 1rem',
                marginBottom: '1.5rem',
                textAlign: 'left',
                display: 'flex',
                alignItems: 'center',
                gap: '0.75rem',
                maxWidth: '100%',
                boxSizing: 'border-box',
              }}
            >
              <div
                style={{
                  width: '34px',
                  height: '34px',
                  borderRadius: '8px',
                  background: 'rgba(239, 68, 68, 0.15)',
                  border: '1px solid rgba(239, 68, 68, 0.3)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: '#f87171',
                  flexShrink: 0,
                }}
              >
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                  <polyline points="14 2 14 8 20 8" />
                </svg>
              </div>
              <div style={{ minWidth: 0, flex: 1 }}>
                <div
                  style={{
                    color: '#f4f4f6',
                    fontSize: '0.84rem',
                    fontWeight: 600,
                    overflowWrap: 'anywhere',
                    wordBreak: 'break-all',
                    lineHeight: 1.35,
                    maxHeight: '4.2em',
                    overflowY: 'auto',
                  }}
                  title={fileToDelete.filename}
                >
                  {fileToDelete.filename}
                </div>
                {fileToDelete.size !== undefined && (
                  <div style={{ color: '#71717a', fontSize: '0.74rem', marginTop: '0.2rem' }}>
                    {formatBytes(fileToDelete.size)}
                  </div>
                )}
              </div>
            </div>

            <div style={{ display: 'flex', gap: '0.75rem' }}>
              <button
                type="button"
                onClick={() => setFileToDelete(null)}
                disabled={isDeleting}
                style={{
                  flex: 1,
                  background: 'rgba(255, 255, 255, 0.06)',
                  border: '1px solid rgba(255, 255, 255, 0.12)',
                  color: '#e4e4e7',
                  padding: '0.65rem',
                  borderRadius: '10px',
                  fontSize: '0.85rem',
                  fontWeight: 600,
                  cursor: isDeleting ? 'not-allowed' : 'pointer',
                }}
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={confirmDelete}
                disabled={isDeleting}
                style={{
                  flex: 1,
                  background: '#dc2626',
                  border: 'none',
                  color: '#fff',
                  padding: '0.65rem',
                  borderRadius: '10px',
                  fontSize: '0.85rem',
                  fontWeight: 600,
                  cursor: isDeleting ? 'not-allowed' : 'pointer',
                  boxShadow: '0 4px 14px rgba(220, 38, 38, 0.35)',
                }}
              >
                {isDeleting ? 'Deleting...' : 'Delete File'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Floating Upload Success Toast Notification */}
      {uploadToast && (
        <div
          style={{
            position: 'fixed',
            bottom: '2rem',
            right: '2rem',
            zIndex: 9999,
            background: 'rgba(18, 19, 24, 0.95)',
            border: '1px solid rgba(34, 197, 94, 0.4)',
            borderRadius: '12px',
            padding: '0.85rem 1.25rem',
            boxShadow: '0 10px 30px rgba(0, 0, 0, 0.8), 0 0 20px rgba(34, 197, 94, 0.2)',
            display: 'flex',
            alignItems: 'center',
            gap: '0.75rem',
            color: '#f4f4f6',
            fontSize: '0.85rem',
            animation: 'fadeIn 0.2s ease-out',
            backdropFilter: 'blur(10px)',
            maxWidth: '420px',
            boxSizing: 'border-box',
          }}
        >
          <div
            style={{
              width: '24px',
              height: '24px',
              borderRadius: '50%',
              background: 'rgba(34, 197, 94, 0.2)',
              border: '1px solid rgba(34, 197, 94, 0.4)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#4ade80',
              flexShrink: 0,
            }}
          >
            ✓
          </div>
          <div style={{ minWidth: 0, flex: 1 }}>
            <div style={{ fontWeight: 600, color: '#4ade80' }}>Upload Successful</div>
            <div
              style={{
                color: '#d1d5db',
                fontSize: '0.78rem',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}
              title={uploadToast.filename}
            >
              "{uploadToast.filename}" has been stored in S3.
            </div>
          </div>
        </div>
      )}

      {/* Floating Delete Confirmation Toast Notification */}
      {deleteToast && (
        <div
          style={{
            position: 'fixed',
            bottom: '2rem',
            right: '2rem',
            zIndex: 9999,
            background: 'rgba(18, 19, 24, 0.95)',
            border: '1px solid rgba(239, 68, 68, 0.4)',
            borderRadius: '12px',
            padding: '0.85rem 1.25rem',
            boxShadow: '0 10px 30px rgba(0, 0, 0, 0.8), 0 0 20px rgba(239, 68, 68, 0.2)',
            display: 'flex',
            alignItems: 'center',
            gap: '0.75rem',
            color: '#f4f4f6',
            fontSize: '0.85rem',
            animation: 'fadeIn 0.2s ease-out',
            backdropFilter: 'blur(10px)',
            maxWidth: '420px',
            boxSizing: 'border-box',
          }}
        >
          <div
            style={{
              width: '24px',
              height: '24px',
              borderRadius: '50%',
              background: 'rgba(239, 68, 68, 0.2)',
              border: '1px solid rgba(239, 68, 68, 0.4)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#f87171',
              flexShrink: 0,
            }}
          >
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
              <polyline points="3 6 5 6 21 6" />
              <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" />
            </svg>
          </div>
          <div style={{ minWidth: 0, flex: 1 }}>
            <div style={{ fontWeight: 600, color: '#f87171' }}>File Deleted</div>
            <div
              style={{
                color: '#d1d5db',
                fontSize: '0.78rem',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}
              title={deleteToast.filename}
            >
              "{deleteToast.filename}" has been removed from S3.
            </div>
          </div>
        </div>
      )}
    </div>
  );

  if (!isModal) {
    return content;
  }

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
        padding: '1.5rem',
        boxSizing: 'border-box',
      }}
      onClick={onClose}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          width: '100%',
          maxWidth: '900px',
          maxHeight: '90vh',
          background: '#121318',
          border: '1px solid rgba(255, 255, 255, 0.12)',
          borderRadius: '16px',
          padding: '1.75rem',
          boxShadow: '0 25px 60px -15px rgba(0, 0, 0, 0.9), 0 0 30px rgba(168, 85, 247, 0.15)',
          overflowY: 'auto',
          boxSizing: 'border-box',
        }}
      >
        {content}
      </div>
    </div>
  );
}
