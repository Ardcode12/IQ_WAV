import React, { useState, useMemo, useEffect } from 'react';
import {
  processBits,
  decodeToAscii,
  decodeToHex,
  smartAutoDetect,
  AutoDetectResult,
} from '../../utils/bitDecoder';

interface BitstreamViewProps {
  bits: string; // raw "010101..." string from demodulator
  segments?: Array<{
    start: number;
    end: number;
    type: 'header' | 'payload' | 'unknown';
    sync_word?: string;
    confidence?: number;
  }>;
  maxDisplay?: number;
  groupSize?: number;
}

export const BitstreamView: React.FC<BitstreamViewProps> = ({
  bits: externalBits,
  segments = [],
  maxDisplay = 2048,
  groupSize = 8,
}) => {
  // Custom bits input state (allows user to paste external bitstreams)
  const [customBits, setCustomBits] = useState<string>('');
  const [useCustom, setUseCustom] = useState<boolean>(false);
  const [showCustomInput, setShowCustomInput] = useState<boolean>(false);

  // Active bits string
  const activeRawBits = useMemo(() => {
    const raw = useCustom ? customBits : externalBits;
    return (raw || '').replace(/[^01]/g, '');
  }, [useCustom, customBits, externalBits]);

  // View mode: raw binary bits, decoded ascii text, or hex dump
  const [viewMode, setViewMode] = useState<'bits' | 'text' | 'hex'>('bits');

  // Decoder tuning settings
  const [invert, setInvert] = useState<boolean>(false);
  const [offset, setOffset] = useState<number>(0);
  const [desampleMode, setDesampleMode] = useState<
    'none' | 'auto-collapse' | '2x' | '3x' | '4x' | '8x'
  >('none');
  const [detectedUnit, setDetectedUnit] = useState<number | undefined>(undefined);
  const [autoDetectInfo, setAutoDetectInfo] = useState<AutoDetectResult | null>(null);

  // Copy feedback state
  const [copied, setCopied] = useState<boolean>(false);

  // Perform Smart Auto-Decode
  const handleSmartDecode = () => {
    if (!activeRawBits) return;
    const result = smartAutoDetect(activeRawBits);
    setAutoDetectInfo(result);
    setInvert(result.invert);
    setOffset(result.offset);
    setDesampleMode(result.desampleMode);
    setDetectedUnit(result.unit);
    setViewMode('text');
  };

  // Reset auto-detect badge when bits change
  useEffect(() => {
    setAutoDetectInfo(null);
  }, [activeRawBits]);

  // Process bits based on active decoder tuning
  const processedBits = useMemo(() => {
    return processBits(activeRawBits, desampleMode, invert, offset, detectedUnit);
  }, [activeRawBits, desampleMode, invert, offset, detectedUnit]);

  // Decoded ASCII text representation
  const asciiResult = useMemo(() => {
    return decodeToAscii(processedBits);
  }, [processedBits]);

  // Decoded Hex dump representation
  const hexRows = useMemo(() => {
    return decodeToHex(processedBits);
  }, [processedBits]);

  // Binary grouped view (for 'bits' mode)
  const displayBits = activeRawBits.slice(0, maxDisplay);
  const segmentMap = useMemo(() => {
    const map: Record<number, 'header' | 'payload' | 'unknown'> = {};
    for (const seg of segments) {
      for (let i = seg.start; i < Math.min(seg.end, maxDisplay); i++) {
        map[i] = seg.type;
      }
    }
    return map;
  }, [segments, maxDisplay]);

  const groupedBits = useMemo(() => {
    const groups: { bits: string; type: string; start: number }[] = [];
    for (let i = 0; i < displayBits.length; i += groupSize) {
      const chunk = displayBits.slice(i, i + groupSize);
      const type = segmentMap[i] ?? 'unknown';
      const last = groups[groups.length - 1];
      if (last && last.type === type && last.bits.length < groupSize * 4) {
        last.bits += chunk;
      } else {
        groups.push({ bits: chunk, type, start: i });
      }
    }
    return groups;
  }, [displayBits, segmentMap, groupSize]);

  // Copy text handler
  const handleCopy = (content: string) => {
    if (!content) return;
    navigator.clipboard.writeText(content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  // Download text file handler
  const handleDownloadText = (content: string, filename = 'decoded_message.txt') => {
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const hasBits = activeRawBits.length > 0;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      {/* ── Top Toolbar ── */}
      <div className="bitstream-toolbar">
        {/* Left: View Mode Pills */}
        <div className="mode-toggle-group">
          <button
            className={`mode-toggle-btn ${viewMode === 'bits' ? 'active' : ''}`}
            onClick={() => setViewMode('bits')}
          >
            <span>0101</span> Raw Bits
          </button>
          <button
            className={`mode-toggle-btn ${viewMode === 'text' ? 'active' : ''}`}
            onClick={() => setViewMode('text')}
          >
            <span>Aa</span> Decoded Text
          </button>
          <button
            className={`mode-toggle-btn ${viewMode === 'hex' ? 'active' : ''}`}
            onClick={() => setViewMode('hex')}
          >
            <span>0x</span> Hex Dump
          </button>
        </div>

        {/* Right: Actions (Smart Decode & Custom Bits Toggle) */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          <button
            className="decode-action-btn"
            onClick={handleSmartDecode}
            disabled={!hasBits}
            title="Automatically detect BPSK polarity, oversampling, and frame offsets to extract readable text"
          >
            <span>✨</span> Decode Message
          </button>

          <button
            className="btn btn-secondary btn-sm"
            onClick={() => setShowCustomInput(!showCustomInput)}
            style={{ fontSize: '0.75rem' }}
          >
            {showCustomInput ? '▲ Hide Custom Input' : '📋 Paste Custom Bits'}
          </button>
        </div>
      </div>

      {/* ── Custom Bitstream Input Area (Collapsible) ── */}
      {showCustomInput && (
        <div
          style={{
            background: 'var(--bg-elevated)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: '0.75rem',
            animation: 'fadeIn 0.2s ease',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.375rem' }}>
            <span style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
              Paste Custom Bitstream (0s and 1s):
            </span>
            <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
              <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                {customBits.replace(/[^01]/g, '').length.toLocaleString()} bits
              </span>
              <label style={{ fontSize: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.3rem', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={useCustom}
                  onChange={(e) => setUseCustom(e.target.checked)}
                />
                Use Custom Stream
              </label>
            </div>
          </div>
          <textarea
            className="form-input"
            rows={3}
            placeholder="Paste raw bitstream here (e.g. 111100000011110000000000111111000...)..."
            value={customBits}
            onChange={(e) => {
              setCustomBits(e.target.value);
              if (!useCustom && e.target.value.trim().length > 0) {
                setUseCustom(true);
              }
            }}
            style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', width: '100%', resize: 'vertical' }}
          />
          {useCustom && (
            <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: '0.375rem' }}>
              <span style={{ fontSize: '0.7rem', color: 'var(--accent-signal)' }}>
                ● Active: Decoding custom bitstream
              </span>
              <button
                className="btn btn-ghost btn-sm"
                style={{ fontSize: '0.7rem', padding: '0.15rem 0.5rem' }}
                onClick={() => {
                  setUseCustom(false);
                  setCustomBits('');
                }}
              >
                Reset to Demodulated Signal Bits
              </button>
            </div>
          )}
        </div>
      )}

      {/* ── Auto-Detect Notice Banner ── */}
      {autoDetectInfo && (
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            background: 'rgba(57, 255, 136, 0.08)',
            border: '1px solid rgba(57, 255, 136, 0.3)',
            borderRadius: 'var(--radius-md)',
            padding: '0.5rem 0.75rem',
            fontSize: '0.75rem',
            color: 'var(--text-primary)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <span style={{ color: 'var(--accent-signal)', fontWeight: 600 }}>✨ Auto-Decoded:</span>
            <span>{autoDetectInfo.explanation}</span>
          </div>
          <button
            className="btn btn-ghost btn-sm"
            style={{ fontSize: '0.7rem', padding: '0.1rem 0.4rem' }}
            onClick={() => setAutoDetectInfo(null)}
          >
            ✕
          </button>
        </div>
      )}

      {/* ── Decoder Fine-Tuning Controls Bar ── */}
      {(viewMode === 'text' || viewMode === 'hex') && (
        <div className="decoder-controls-bar">
          {/* Invert polarity toggle */}
          <div className="control-item">
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.375rem', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={invert}
                onChange={(e) => setInvert(e.target.checked)}
              />
              <span style={{ fontWeight: 500 }}>Invert Polarity (0 ↔ 1)</span>
            </label>
            <span
              style={{
                fontSize: '0.65rem',
                color: invert ? 'var(--accent-signal)' : 'var(--text-muted)',
                background: invert ? 'rgba(57, 255, 136, 0.1)' : 'transparent',
                padding: '1px 4px',
                borderRadius: 2,
              }}
            >
              {invert ? '180° Inverted' : 'Normal'}
            </span>
          </div>

          {/* Desample / Run Collapse */}
          <div className="control-item">
            <span style={{ color: 'var(--text-secondary)' }}>Baud / Run Sync:</span>
            <select
              className="form-input"
              style={{ fontSize: '0.75rem', padding: '0.2rem 0.5rem', width: 'auto' }}
              value={desampleMode}
              onChange={(e) =>
                setDesampleMode(
                  e.target.value as 'none' | 'auto-collapse' | '2x' | '3x' | '4x' | '8x'
                )
              }
            >
              <option value="none">1:1 (No Desampling)</option>
              <option value="auto-collapse">✨ Auto-Collapse Runs (~3.33x)</option>
              <option value="2x">2x Decimation</option>
              <option value="3x">3x Decimation</option>
              <option value="4x">4x Decimation</option>
              <option value="8x">8x Decimation</option>
            </select>
          </div>

          {/* Bit Shift / Offset */}
          <div className="control-item">
            <span style={{ color: 'var(--text-secondary)' }}>Bit Offset:</span>
            <button
              className="btn btn-secondary btn-sm"
              style={{ padding: '0.15rem 0.4rem', fontSize: '0.7rem' }}
              onClick={() => setOffset((prev) => (prev > 0 ? prev - 1 : 7))}
              title="Shift 1 bit left"
            >
              ◀
            </button>
            <span
              style={{
                fontFamily: 'var(--font-mono)',
                fontWeight: 600,
                color: 'var(--accent-signal)',
                minWidth: '18px',
                textAlign: 'center',
              }}
            >
              {offset}
            </span>
            <button
              className="btn btn-secondary btn-sm"
              style={{ padding: '0.15rem 0.4rem', fontSize: '0.7rem' }}
              onClick={() => setOffset((prev) => (prev < 7 ? prev + 1 : 0))}
              title="Shift 1 bit right"
            >
              ▶
            </button>
          </div>

          {/* Quick Smart Re-detect */}
          <button
            className="btn btn-ghost btn-sm"
            onClick={handleSmartDecode}
            style={{ marginLeft: 'auto', fontSize: '0.7rem', color: 'var(--accent-signal)' }}
          >
            ↺ Re-detect
          </button>
        </div>
      )}

      {/* ── Main Display Modes ── */}
      {!hasBits ? (
        <div
          style={{
            color: 'var(--text-muted)',
            fontSize: '0.8rem',
            textAlign: 'center',
            padding: '2rem',
            background: 'var(--bg-base)',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border)',
          }}
        >
          No bitstream available. Run demodulation on an ingested signal, or click{' '}
          <strong
            style={{ color: 'var(--accent-signal)', cursor: 'pointer', textDecoration: 'underline' }}
            onClick={() => setShowCustomInput(true)}
          >
            Paste Custom Bits
          </strong>{' '}
          to decode an external bitstream.
        </div>
      ) : (
        <>
          {/* 1. ASCII Text Mode */}
          {viewMode === 'text' && (
            <div className="decoder-card">
              {/* Highlighted Extracted Message (Actual Value) */}
              {asciiResult.baseMessage && (
                <div
                  style={{
                    background: 'linear-gradient(135deg, rgba(57, 255, 136, 0.15), rgba(61, 217, 255, 0.08))',
                    border: '1px solid var(--accent-signal)',
                    borderRadius: 'var(--radius-md)',
                    padding: '0.875rem 1.125rem',
                    marginBottom: '1rem',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    flexWrap: 'wrap',
                    gap: '0.75rem',
                    boxShadow: '0 0 16px rgba(57, 255, 136, 0.12)',
                  }}
                >
                  <div>
                    <div
                      style={{
                        fontSize: '0.7rem',
                        textTransform: 'uppercase',
                        letterSpacing: '0.08em',
                        color: 'var(--accent-signal)',
                        fontWeight: 600,
                        marginBottom: '4px',
                      }}
                    >
                      Extracted Message (Actual Value)
                    </div>
                    <div
                      style={{
                        fontSize: '1.4rem',
                        fontWeight: 700,
                        color: '#ffffff',
                        fontFamily: 'var(--font-mono)',
                        letterSpacing: '0.04em',
                      }}
                    >
                      "{asciiResult.baseMessage}"
                    </div>
                  </div>
                  <button
                    className="btn btn-primary btn-sm"
                    onClick={() => handleCopy(asciiResult.baseMessage)}
                    style={{ padding: '0.45rem 1.1rem', fontSize: '0.8125rem' }}
                  >
                    {copied ? '✓ Copied!' : '📋 Copy Message'}
                  </button>
                </div>
              )}

              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  marginBottom: '0.625rem',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <span style={{ fontSize: '0.8125rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                    Full Decoded Stream (Continuous Transmissions)
                  </span>
                  <span
                    className="badge"
                    style={{
                      background:
                        asciiResult.letterRatio > 0.6
                          ? 'rgba(57,255,136,0.15)'
                          : 'rgba(255,255,255,0.06)',
                      color:
                        asciiResult.letterRatio > 0.6
                          ? 'var(--accent-signal)'
                          : 'var(--text-secondary)',
                      fontSize: '0.7rem',
                    }}
                  >
                    {asciiResult.letterRatio > 0.6
                      ? '✓ Readable English Text'
                      : `${Math.round(asciiResult.printableRatio * 100)}% Printable`}
                  </span>
                </div>

                <div style={{ display: 'flex', gap: '0.375rem' }}>
                  <button
                    className="btn btn-secondary btn-sm"
                    onClick={() => handleCopy(asciiResult.text)}
                    disabled={!asciiResult.text}
                  >
                    {copied ? '✓ Copied!' : '📋 Copy All'}
                  </button>
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() => handleDownloadText(asciiResult.text)}
                    disabled={!asciiResult.text}
                  >
                    ⬇ Save .txt
                  </button>
                </div>
              </div>

              {/* Decoded Text Box */}
              <div className="decoder-text-display">
                {asciiResult.text.length > 0 ? (
                  asciiResult.text
                ) : (
                  <span style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>
                    No 8-bit characters could be formed from the current bitstream settings.
                  </span>
                )}
              </div>

              {/* Message Stats */}
              <div
                style={{
                  display: 'flex',
                  gap: '1.5rem',
                  marginTop: '0.625rem',
                  fontSize: '0.7rem',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--text-muted)',
                  flexWrap: 'wrap',
                }}
              >
                <span>
                  Characters: <strong style={{ color: 'var(--text-primary)' }}>{asciiResult.totalBytes.toLocaleString()}</strong>
                </span>
                <span>
                  Printable Ratio:{' '}
                  <strong style={{ color: 'var(--accent-signal)' }}>
                    {Math.round(asciiResult.printableRatio * 100)}%
                  </strong>
                </span>
                <span>
                  Alphabet / Space:{' '}
                  <strong style={{ color: 'var(--accent-data)' }}>
                    {Math.round(asciiResult.letterRatio * 100)}%
                  </strong>
                </span>
                <span>
                  Processed Bits:{' '}
                  <strong style={{ color: 'var(--text-secondary)' }}>
                    {processedBits.length.toLocaleString()}
                  </strong>
                </span>
              </div>
            </div>
          )}

          {/* 2. Hex Dump Mode */}
          {viewMode === 'hex' && (
            <div className="decoder-card">
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  marginBottom: '0.625rem',
                }}
              >
                <span style={{ fontSize: '0.8125rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                  Hexadecimal Protocol Dump (16 bytes/line)
                </span>
                <button
                  className="btn btn-secondary btn-sm"
                  onClick={() =>
                    handleCopy(
                      hexRows.map((r) => `${r.offset}  ${r.hex}  |${r.ascii}|`).join('\n')
                    )
                  }
                  disabled={hexRows.length === 0}
                >
                  {copied ? '✓ Copied!' : '📋 Copy Hex'}
                </button>
              </div>

              <div
                style={{
                  maxHeight: '240px',
                  overflowY: 'auto',
                  background: '#080c10',
                  border: '1px solid rgba(61, 217, 255, 0.2)',
                  borderRadius: 'var(--radius-md)',
                  padding: '0.5rem',
                }}
              >
                <table className="hex-dump-table">
                  <tbody>
                    {hexRows.map((row) => (
                      <tr key={row.offset}>
                        <td className="hex-offset">{row.offset}</td>
                        <td className="hex-bytes">{row.hex}</td>
                        <td className="hex-ascii">|{row.ascii}|</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div
                style={{
                  marginTop: '0.5rem',
                  fontSize: '0.7rem',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--text-muted)',
                }}
              >
                Total Bytes: <strong style={{ color: 'var(--text-primary)' }}>{asciiResult.totalBytes.toLocaleString()}</strong>
              </div>
            </div>
          )}

          {/* 3. Raw Bits Mode */}
          {viewMode === 'bits' && (
            <div>
              {/* Segment Legend */}
              {segments.length > 0 && (
                <div
                  style={{
                    display: 'flex',
                    gap: '1rem',
                    marginBottom: '0.625rem',
                    fontSize: '0.7rem',
                  }}
                >
                  <span>
                    <span
                      style={{
                        background: 'rgba(57,255,136,0.15)',
                        padding: '0 4px',
                        borderRadius: 2,
                      }}
                    >
                      ■
                    </span>{' '}
                    Header/Sync
                  </span>
                  <span>
                    <span
                      style={{
                        background: 'rgba(61,217,255,0.08)',
                        padding: '0 4px',
                        borderRadius: 2,
                      }}
                    >
                      ■
                    </span>{' '}
                    Payload
                  </span>
                  <span style={{ color: 'var(--text-muted)' }}>■ Unknown</span>
                </div>
              )}

              <div className="bitstream-view">
                {groupedBits.map((group, idx) => (
                  <span
                    key={idx}
                    className={`bit-${group.type}`}
                    title={`Offset: ${group.start} (${group.type})`}
                  >
                    {group.bits.replace(/(.{8})/g, '$1 ')}
                  </span>
                ))}
                {activeRawBits.length > maxDisplay && (
                  <span style={{ color: 'var(--text-muted)' }}>
                    {' '}
                    …{(activeRawBits.length - maxDisplay).toLocaleString()} more bits
                  </span>
                )}
              </div>

              {/* Bitstream Stats */}
              <div
                style={{
                  display: 'flex',
                  gap: '1.5rem',
                  marginTop: '0.5rem',
                  fontSize: '0.7rem',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--text-muted)',
                }}
              >
                <span>
                  Total:{' '}
                  <strong style={{ color: 'var(--text-secondary)' }}>
                    {activeRawBits.length.toLocaleString()}
                  </strong>{' '}
                  bits
                </span>
                <span>
                  Sync hits:{' '}
                  <strong style={{ color: 'var(--accent-signal)' }}>
                    {segments.filter((s) => s.type === 'header').length}
                  </strong>
                </span>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};
