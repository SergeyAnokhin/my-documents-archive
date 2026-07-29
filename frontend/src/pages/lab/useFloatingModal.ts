import { useEffect, useRef, useState } from "react";
import type { LabResult } from "../../types";

const INITIAL_POS = { x: 24, y: 80 };

/** Drag state for the floating full-text modal: which result is open and where it sits. */
export function useFloatingModal() {
  const [expandedResult, setExpandedResult] = useState<LabResult | null>(null);
  const [modalPos, setModalPos] = useState(INITIAL_POS);
  const dragStart = useRef<{ mx: number; my: number; px: number; py: number } | null>(null);

  /** Open a result, always resetting the modal to its starting corner. */
  const openResult = (r: LabResult) => {
    setExpandedResult(r);
    setModalPos(INITIAL_POS);
  };

  const closeModal = () => setExpandedResult(null);

  const onModalDragStart = (e: React.MouseEvent, curPos: { x: number; y: number }) => {
    dragStart.current = { mx: e.clientX, my: e.clientY, px: curPos.x, py: curPos.y };
    e.preventDefault();
  };

  useEffect(() => {
    const onMove = (e: MouseEvent) => {
      if (!dragStart.current) return;
      const dx = e.clientX - dragStart.current.mx;
      const dy = e.clientY - dragStart.current.my;
      setModalPos({
        x: Math.max(0, dragStart.current.px + dx),
        y: Math.max(0, dragStart.current.py + dy),
      });
    };
    const onUp = () => { dragStart.current = null; };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
  }, []);

  return { expandedResult, modalPos, openResult, closeModal, onModalDragStart };
}
