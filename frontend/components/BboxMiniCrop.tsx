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

/**
 * Vẽ trực tiếp ô ảnh cắt mini trên <canvas> từ ảnh học bạ gốc theo bbox chuẩn hóa (+ đệm 3px)
 * để thí sinh / cán bộ đối chiếu 1:1 ngay cạnh ô điểm (tốn 0 dung lượng lưu trữ thêm).
 */
export function BboxMiniCrop({
  imageUrl,
  bbox,
  width = 76,
  height = 30,
  paddingPx = 3,
  onClick,
  title = "Bấm để xem vị trí trên ảnh học bạ",
  className = "",
}: BboxMiniCropProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !imageUrl || !bbox || bbox.length !== 4) return;

    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      const ctx = canvas.getContext("2d");
      if (!ctx) return;

      const [nx, ny, nw, nh] = bbox;
      const sx = Math.max(0, nx * img.naturalWidth - paddingPx);
      const sy = Math.max(0, ny * img.naturalHeight - paddingPx);
      const sw = Math.min(img.naturalWidth - sx, nw * img.naturalWidth + paddingPx * 2);
      const sh = Math.min(img.naturalHeight - sy, nh * img.naturalHeight + paddingPx * 2);

      ctx.clearRect(0, 0, width, height);
      ctx.fillStyle = "#f8fafc";
      ctx.fillRect(0, 0, width, height);
      if (sw > 0 && sh > 0) {
        ctx.drawImage(img, sx, sy, sw, sh, 0, 0, width, height);
      }
    };
    img.src = resolveBackendUrl(imageUrl);
  }, [imageUrl, bbox, width, height, paddingPx]);

  if (!imageUrl || !bbox || bbox.length !== 4) {
    return null;
  }

  return (
    <canvas
      ref={canvasRef}
      width={width}
      height={height}
      onClick={onClick}
      title={title}
      className={`rounded border border-slate-300 bg-slate-50 cursor-pointer hover:ring-2 hover:ring-primary transition ${className}`}
    />
  );
}
