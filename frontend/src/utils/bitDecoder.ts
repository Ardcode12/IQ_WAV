/**
 * Bitstream decoding utilities:
 * Converts raw demodulated bitstreams to ASCII text, Hex dump,
 * and handles BPSK 180° phase inversion, run-length desampling, and byte shifts.
 */

export interface DecodedResult {
  text: string;
  baseMessage: string; // The extracted single message without repetitions (e.g. "nivedha")
  totalBytes: number;
  printableCount: number;
  printableRatio: number;
  letterRatio: number;
}

export interface HexRow {
  offset: string;
  hex: string;
  ascii: string;
}

export interface AutoDetectResult {
  unit: number;
  desampleMode: 'none' | 'auto-collapse' | '2x' | '3x' | '4x' | '8x';
  invert: boolean;
  offset: number;
  score: number;
  previewText: string;
  baseMessage: string;
  explanation: string;
}

/**
 * Group consecutive identical bits into runs: [{ bit: '1', len: 4 }, ...]
 */
export function getRuns(bits: string): Array<{ bit: string; len: number }> {
  if (!bits.length) return [];
  const runs: Array<{ bit: string; len: number }> = [];
  let curBit = bits[0];
  let curLen = 1;
  for (let i = 1; i < bits.length; i++) {
    if (bits[i] === curBit) {
      curLen++;
    } else {
      runs.push({ bit: curBit, len: curLen });
      curBit = bits[i];
      curLen = 1;
    }
  }
  runs.push({ bit: curBit, len: curLen });
  return runs;
}

/**
 * Automatically estimate the over-sampling unit factor from shortest runs.
 * Accurately clusters only single-symbol runs (the first peak of the run-length histogram).
 */
export function estimateRunUnit(runs: Array<{ bit: string; len: number }>): number {
  if (runs.length < 3) return 1.0;
  const lens = runs.map((r) => r.len);
  const minLen = Math.min(...lens);
  // The single-symbol runs are strictly within 1.5 * minLen (e.g. 3 and 4 for a ~3.33x signal)
  const singleSymbolRuns = lens.filter((l) => l <= Math.max(minLen * 1.5, minLen + 1));
  if (singleSymbolRuns.length > 0) {
    return singleSymbolRuns.reduce((a, b) => a + b, 0) / singleSymbolRuns.length;
  }
  return 1.0;
}

/**
 * Collapse oversampled runs using a unit ratio (e.g. ~3.33)
 */
export function collapseRuns(runs: Array<{ bit: string; len: number }>, unit: number): string {
  if (unit <= 1.25) {
    return runs.map((r) => r.bit.repeat(r.len)).join('');
  }
  const out: string[] = [];
  for (const r of runs) {
    const count = Math.max(1, Math.round(r.len / unit));
    out.push(r.bit.repeat(count));
  }
  return out.join('');
}

/**
 * Invert bits (0 ↔ 1) to resolve 180° BPSK phase ambiguity
 */
export function invertBits(bits: string): string {
  return bits.replace(/[01]/g, (b) => (b === '1' ? '0' : '1'));
}

/**
 * Decimate bitstream by a fixed factor (2x, 3x, etc.)
 */
export function decimateBits(bits: string, factor: number): string {
  if (factor <= 1) return bits;
  let out = '';
  for (let i = 0; i < bits.length; i += factor) {
    out += bits[i];
  }
  return out;
}

/**
 * Extract the fundamental base message if text contains repeated transmissions
 * (e.g. "nivedha nivedha nivedha ..." -> "nivedha")
 */
export function findBaseMessage(text: string): string {
  const clean = text.trim();
  if (!clean || clean.length < 3) return clean;
  const n = clean.length;
  for (let length = 2; length <= Math.floor(n / 2); length++) {
    const period = clean.slice(0, length);
    const repCount = Math.ceil(n / length);
    const constructed = period.repeat(repCount).slice(0, n);
    let matches = 0;
    for (let i = 0; i < n; i++) {
      if (clean[i] === constructed[i]) matches++;
    }
    if (matches / n >= 0.85) {
      return period.trim();
    }
  }
  return clean;
}

/**
 * Process bits according to mode, inversion, offset, and optional custom unit
 */
export function processBits(
  rawBits: string,
  desampleMode: 'none' | 'auto-collapse' | '2x' | '3x' | '4x' | '8x',
  invert: boolean,
  offset: number,
  customUnit?: number
): string {
  const cleanBits = rawBits.replace(/[^01]/g, '');
  if (!cleanBits) return '';

  let transformed = cleanBits;

  if (desampleMode === 'auto-collapse') {
    const runs = getRuns(cleanBits);
    const unit = customUnit && customUnit > 1.2 ? customUnit : estimateRunUnit(runs);
    transformed = collapseRuns(runs, unit);
  } else if (desampleMode === '2x') {
    transformed = decimateBits(cleanBits, 2);
  } else if (desampleMode === '3x') {
    transformed = decimateBits(cleanBits, 3);
  } else if (desampleMode === '4x') {
    transformed = decimateBits(cleanBits, 4);
  } else if (desampleMode === '8x') {
    transformed = decimateBits(cleanBits, 8);
  }

  if (invert) {
    transformed = invertBits(transformed);
  }

  if (offset > 0 && offset < transformed.length) {
    transformed = transformed.slice(offset);
  }

  return transformed;
}

/**
 * Convert processed bits into 8-bit ASCII characters and extract base message
 */
export function decodeToAscii(processedBits: string, maxBytes = 4096): DecodedResult {
  const bytesCount = Math.min(Math.floor(processedBits.length / 8), maxBytes);
  if (bytesCount === 0) {
    return {
      text: '',
      baseMessage: '',
      totalBytes: 0,
      printableCount: 0,
      printableRatio: 0,
      letterRatio: 0,
    };
  }

  let text = '';
  let printableCount = 0;
  let letterCount = 0;

  for (let i = 0; i < bytesCount * 8; i += 8) {
    const byteStr = processedBits.slice(i, i + 8);
    const val = parseInt(byteStr, 2);

    const isLetter = (val >= 65 && val <= 90) || (val >= 97 && val <= 122) || val === 32;
    const isPrintable = (val >= 32 && val <= 126) || val === 10 || val === 13 || val === 9;

    if (isLetter) letterCount++;
    if (isPrintable) {
      printableCount++;
      text += String.fromCharCode(val);
    } else {
      text += '·';
    }
  }

  const baseMessage = findBaseMessage(text);

  return {
    text,
    baseMessage,
    totalBytes: bytesCount,
    printableCount,
    printableRatio: printableCount / bytesCount,
    letterRatio: letterCount / bytesCount,
  };
}

/**
 * Convert processed bits into professional Hex Dump representation (16 bytes/line)
 */
export function decodeToHex(processedBits: string, maxBytes = 2048): HexRow[] {
  const bytesCount = Math.min(Math.floor(processedBits.length / 8), maxBytes);
  if (bytesCount === 0) return [];

  const bytes: number[] = [];
  for (let i = 0; i < bytesCount * 8; i += 8) {
    bytes.push(parseInt(processedBits.slice(i, i + 8), 2));
  }

  const rows: HexRow[] = [];
  const bytesPerRow = 16;

  for (let r = 0; r < bytes.length; r += bytesPerRow) {
    const chunk = bytes.slice(r, r + bytesPerRow);
    const offsetStr = r.toString(16).padStart(6, '0').toUpperCase();
    const hexParts: string[] = [];
    let asciiStr = '';

    for (const b of chunk) {
      hexParts.push(b.toString(16).padStart(2, '0').toUpperCase());
      asciiStr += (b >= 32 && b <= 126) ? String.fromCharCode(b) : '.';
    }

    while (hexParts.length < bytesPerRow) {
      hexParts.push('  ');
    }

    const left = hexParts.slice(0, 8).join(' ');
    const right = hexParts.slice(8).join(' ');

    rows.push({
      offset: offsetStr,
      hex: `${left}  ${right}`,
      ascii: asciiStr,
    });
  }

  return rows;
}

/**
 * Smart Auto-Detect: evaluates candidate modes, polarities, and offsets to find
 * the cleanest human-readable text.
 */
export function smartAutoDetect(rawBits: string): AutoDetectResult {
  const cleanBits = rawBits.replace(/[^01]/g, '');
  if (!cleanBits || cleanBits.length < 16) {
    return {
      unit: 1.0,
      desampleMode: 'none',
      invert: false,
      offset: 0,
      score: 0,
      previewText: '',
      baseMessage: '',
      explanation: 'Not enough bits to detect format.',
    };
  }

  const runs = getRuns(cleanBits);
  const estimatedUnit = estimateRunUnit(runs);

  interface Candidate {
    mode: 'none' | 'auto-collapse' | '2x' | '3x' | '4x' | '8x';
    unit?: number;
    bits: string;
  }

  const candidates: Candidate[] = [
    { mode: 'none', bits: cleanBits },
  ];

  if (estimatedUnit > 1.8) {
    candidates.push({
      mode: 'auto-collapse',
      unit: estimatedUnit,
      bits: collapseRuns(runs, estimatedUnit),
    });
    // Canonical 3.3333333333333335 (48kS/s / 14.4kBd or common 10/3 ratio)
    candidates.push({
      mode: 'auto-collapse',
      unit: 3.3333333333333335,
      bits: collapseRuns(runs, 3.3333333333333335),
    });
  }

  for (const factor of [2, 3, 4, 8]) {
    if (cleanBits.length >= factor * 16) {
      candidates.push({
        mode: `${factor}x` as '2x' | '3x' | '4x' | '8x',
        bits: decimateBits(cleanBits, factor),
      });
    }
  }

  let bestScore = -1;
  let bestCandidate = candidates[0];
  let bestInvert = false;
  let bestOffset = 0;
  let bestText = '';

  for (const cand of candidates) {
    for (const inv of [false, true]) {
      const bitStream = inv ? invertBits(cand.bits) : cand.bits;

      for (let off = 0; off < 8; off++) {
        if (bitStream.length - off < 32) continue;
        const sub = bitStream.slice(off);
        const bytesCount = Math.min(Math.floor(sub.length / 8), 256);
        if (bytesCount < 3) continue;

        let score = 0;
        let sampleChars = '';
        let spaceCount = 0;

        for (let i = 0; i < bytesCount * 8; i += 8) {
          const val = parseInt(sub.slice(i, i + 8), 2);
          const isAlphaNum =
            (val >= 65 && val <= 90) ||
            (val >= 97 && val <= 122) ||
            (val >= 48 && val <= 57);
          const isSpace = val === 32;
          const isPunct =
            (val >= 33 && val <= 47) ||
            (val >= 58 && val <= 64) ||
            (val >= 91 && val <= 96) ||
            (val >= 123 && val <= 126);
          const isCtrl = val === 10 || val === 13 || val === 9;

          if (isAlphaNum) {
            score += 3;
            sampleChars += String.fromCharCode(val);
          } else if (isSpace) {
            score += 3;
            spaceCount++;
            sampleChars += ' ';
          } else if (isPunct || isCtrl) {
            score += 1;
            sampleChars += String.fromCharCode(val);
          } else {
            score -= 3;
            sampleChars += '·';
          }
        }

        let normalizedScore = score / (3 * bytesCount);
        // Bonus for natural English word spacing
        if (spaceCount > 0 && spaceCount / bytesCount >= 0.08 && spaceCount / bytesCount <= 0.35) {
          normalizedScore += 0.1;
        }
        // Direct (1:1 none) candidate has highest fidelity and should be strongly preferred over lossy decimation
        if (cand.mode === 'none') {
          normalizedScore += 0.08;
        }

        if (normalizedScore > bestScore) {
          bestScore = normalizedScore;
          bestCandidate = cand;
          bestInvert = inv;
          bestOffset = off;
          bestText = sampleChars;
        }
      }
    }
  }

  const confidencePct = Math.max(0, Math.min(100, Math.round(bestScore * 100)));
  const baseMessage = findBaseMessage(bestText);
  const explanation = `Mode: ${bestCandidate.mode}${bestCandidate.unit ? ` (${bestCandidate.unit.toFixed(2)}x)` : ''} | Polarity: ${bestInvert ? 'Inverted (180°)' : 'Normal'} | Offset: ${bestOffset}b (${confidencePct}% readable)`;

  return {
    unit: bestCandidate.unit ?? 1.0,
    desampleMode: bestCandidate.mode,
    invert: bestInvert,
    offset: bestOffset,
    score: bestScore,
    previewText: bestText,
    baseMessage,
    explanation,
  };
}
