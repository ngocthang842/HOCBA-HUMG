"use client";

import React, { useEffect, useRef } from "react";
import { resolveBackendUrl } from "@/lib/api";

interface BboxMiniCropProps {
  imageUrl: string | null | undefined;
  bbox: number[] | null | undefined; // normalized [x, y, w, h]
  width?: number;
  height?: number;
  paddingPx?: number;
  onClick?: () => void;
  title?: string;
  className?: string;
}

const _IMAGE_CACHE = new Map<string, Promise<HTMLImageElement>>();

function loadCachedImage(src: string): Promise<HTMLImageElement> {
  const existing = _IMAGE_CACHE.get(src);
  if (existing) return existing;

  const promise = new Promise<HTMLImageElement>((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = (err) => {
      _IMAGE_CACHE.delete(src);
      reject(err);
    };
    img.src = src;
  });

  _IMAGE_CACHE.set(src, promise);
  return promise;
}

/**
 * Vẽ ô ảnh cắt mini sắc nét chuẩn Retina (giữ nguyên tỷ lệ khung gốc, không kéo giãn ngang)
 * ngay cạnh ô nhập điểm để thí sinh / cán bộ đối chiếu nhanh 1:1.
 */
export function BboxMiniCrop({
  imageUrl,
  bbox,
  width = 42,
  height = 22,
  paddingPx = 4,
  onClick,
  title = "Bấm để gióng vị trí trên ảnh học bạ gốc",
  className = "",
}: BboxMiniCropProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !imageUrl || !bbox || bbox.length !== 4) return;

    let cancelled = false;
    const fullSrc = resolveBackendUrl(imageUrl);

    loadCachedImage(fullSrc)
      .then((img) => {
        if (cancelled || !canvasRef.current) return;
        const dpr = typeof window !== "undefined" ? Math.min(window.devicePixelRatio || 1, 3) : 2;
        const cw = Math.round(width * dpr);
        const ch = Math.round(height * dpr);
        if (canvas.width !== cw) canvas.width = cw;
        if (canvas.height !== ch) canvas.height = ch;

        const ctx = canvas.getContext("2d");
        if (!ctx) return;

        const [nx, ny, nw, nh] = bbox;
        const rawW = nw * img.naturalWidth;
        const rawH = nh * img.naturalHeight;
        const padX = Math.max(paddingPx, rawW * 0.24);
        const padY = Math.max(paddingPx, rawH * 0.26);

        const sx = Math.max(0, nx * img.naturalWidth - padX);
        const sy = Math.max(0, ny * img.naturalHeight - padY);
        const sw = Math.min(img.naturalWidth - sx, rawW + padX * 2);
        const sh = Math.min(img.naturalHeight - sy, rawH + padY * 2);

        ctx.clearRect(0, 0, cw, ch);
        ctx.fillStyle = "#f8fafc";
        ctx.fillRect(0, 0, cw, ch);

        if (sw > 0 && sh > 0) {
          ctx.imageSmoothingEnabled = true;
          ctx.imageSmoothingQuality = "high";
          // Giữ đúng tỷ lệ gốc (object-contain) để chữ số không bị phình to / méo ngang
          const scale = Math.min(cw / sw, ch / sh);
          const dw = sw * scale;
          const dh = sh * scale;
          const dx = (cw - dw) / 2;
          const dy = (ch - dh) / 2;
          ctx.drawImage(img, sx, sy, sw, sh, dx, dy, dw, dh);
        }
      })
      .catch(() => {});

    return () => {
      cancelled = true;
    };
  }, [imageUrl, bbox, width, height, paddingPx]);

  if (!imageUrl || !bbox || bbox.length !== 4) {
    return null;
  }

  return (
    <canvas
      ref={canvasRef}
      style={{ width: `${width}px`, height: `${height}px` }}
      onClick={onClick}
      title={title}
      className={`shrink-0 rounded border border-slate-300/90 bg-slate-50 shadow-2xs cursor-pointer hover:border-primary hover:ring-2 hover:ring-primary/25 transition ${className}`}
    />
  );
}
