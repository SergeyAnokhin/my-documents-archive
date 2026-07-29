import { useEffect, useRef } from "react";
import type { useImageEdit } from "../../hooks/useImageEdit";

interface Options {
  isPdf: boolean;
  cropMode: boolean;
  setCropMode: (v: boolean | ((prev: boolean) => boolean)) => void;
  imageEdit: ReturnType<typeof useImageEdit>;
  zoomAround: (factor: number) => void;
  handleZoomReset: () => void;
  /** Escape with nothing to cancel — leaves the Lab. */
  onExit: () => void;
}

/**
 * OCR Lab keyboard shortcuts: zoom (+/-/Space), rotate (↑/↓), scale presets (1–5),
 * crop toggle (C), and Escape/Enter for the transform edit cycle.
 *
 * The listener is registered once; the handler lives in a ref that is refreshed
 * on every render so it always closes over current state.
 */
export function useLabKeyboard({
  isPdf, cropMode, setCropMode, imageEdit, zoomAround, handleZoomReset, onExit,
}: Options) {
  const handlerRef = useRef<(e: KeyboardEvent) => void>(() => {});

  useEffect(() => {
    const handler = (e: KeyboardEvent) => handlerRef.current(e);
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, []);

  handlerRef.current = (e: KeyboardEvent) => {
    const tag = (e.target as HTMLElement)?.tagName;
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
    if (e.key === "+" || e.key === "=") { e.preventDefault(); zoomAround(1.25); }
    else if (e.key === "-" || e.key === "_") { e.preventDefault(); zoomAround(1 / 1.25); }
    else if (e.key === " ") { e.preventDefault(); handleZoomReset(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); imageEdit.setOutputRotation(r => (r - 90 + 360) % 360); }
    else if (e.key === "ArrowDown") { e.preventDefault(); imageEdit.setOutputRotation(r => (r + 90) % 360); }
    else if (!isPdf && (e.key === "c" || e.key === "C")) { e.preventDefault(); setCropMode(m => !m); if (cropMode) imageEdit.setCropRect(null); }
    else if (!isPdf && e.key === "1") { e.preventDefault(); imageEdit.setOutputScale(1); }
    else if (!isPdf && e.key === "2") { e.preventDefault(); imageEdit.setOutputScale(0.75); }
    else if (!isPdf && e.key === "3") { e.preventDefault(); imageEdit.setOutputScale(0.5); }
    else if (!isPdf && e.key === "4") { e.preventDefault(); imageEdit.setOutputScale(0.25); }
    else if (!isPdf && e.key === "5") { e.preventDefault(); imageEdit.setOutputScale(0.1); }
    else if (e.key === "Escape") {
      e.preventDefault();
      if (cropMode) { setCropMode(false); imageEdit.setCropRect(null); }
      else if (imageEdit.hasTransformChange || !!imageEdit.previewResult) { imageEdit.handleCancel(); }
      else { onExit(); }
    } else if (e.key === "Enter" && (imageEdit.hasTransformChange || !!imageEdit.previewResult) && !imageEdit.isApplying) {
      e.preventDefault();
      imageEdit.handleApply();
    }
  };
}
