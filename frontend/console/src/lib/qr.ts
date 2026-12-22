import { drawingSVG, qrcode } from 'bwip-js/browser'

/**
 * An SVG QR code for [text] (bwip-js, as order-checker's lib/qr.ts). Only the QR encoder is
 * imported, so the rest of bwip-js stays out of the bundle. The SVG holds paths only (no text),
 * so it is safe to put into the page.
 */
export function qrSvg(text: string, scale = 4): string {
  return qrcode({ bcid: 'qrcode', text, scale, padding: 2 }, drawingSVG())
}

/** Seconds until `expiresAt` (ISO), never below zero. */
export function secondsLeft(expiresAt: string, now: number): number {
  return Math.max(0, Math.floor((Date.parse(expiresAt) - now) / 1000))
}

/** 125 → "2:05". */
export function formatLeft(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}
