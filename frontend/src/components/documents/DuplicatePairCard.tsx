import { useEffect, useRef, useState } from "react";
import { Trash2 } from "lucide-react";
import { DocumentCard } from "./DocumentCard";
import { useT } from "../../i18n";
import type { Document, DuplicatePair } from "../../types";
import "./DuplicatePairCard.css";

interface DeleteButtonProps {
  hintLabel: string;
  onDelete: () => void;
}

/** Two-step quick-delete: a plain click arms a warning hint (auto-reverts
 *  after a few seconds); a Ctrl/Cmd+click deletes immediately, armed or not —
 *  lets an experienced user clear out a run of duplicates without waiting
 *  out the hint each time. */
function DeleteButton({ hintLabel, onDelete }: DeleteButtonProps) {
  const [armed, setArmed] = useState(false);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => () => { if (timerRef.current) clearTimeout(timerRef.current); }, []);

  const handleClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (e.ctrlKey || e.metaKey) {
      if (timerRef.current) clearTimeout(timerRef.current);
      onDelete();
      return;
    }
    setArmed(true);
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => setArmed(false), 3000);
  };

  return (
    <button
      className={`dup-delete-btn${armed ? " dup-delete-btn--armed" : ""}`}
      onClick={handleClick}
      title={hintLabel}
    >
      {armed ? <span className="dup-delete-hint">{hintLabel}</span> : <Trash2 size={14} />}
    </button>
  );
}

function DupSide({ doc, onOpen, onDelete }: {
  doc: Document;
  onOpen: (doc: Document) => void;
  onDelete: (docId: number) => void;
}) {
  const { t } = useT();
  return (
    <div className="dup-side">
      <DocumentCard doc={doc} mode="grid" gridSize="md" onClick={() => onOpen(doc)} />
      <DeleteButton hintLabel={t.duplicates.deleteHint} onDelete={() => onDelete(doc.id)} />
    </div>
  );
}

interface Props {
  pair: DuplicatePair;
  onOpen: (doc: Document) => void;
  onDelete: (docId: number) => void;
}

export function DuplicatePairCard({ pair, onOpen, onDelete }: Props) {
  const { t } = useT();
  const breakdown = [
    pair.image_score != null ? `${t.duplicates.imageLabel}: ${Math.round(pair.image_score)}%` : null,
    pair.text_score != null ? `${t.duplicates.textLabel}: ${Math.round(pair.text_score)}%` : null,
  ].filter(Boolean).join(" · ");

  return (
    <div className="dup-pair">
      <span className="dup-pair-score" title={breakdown || undefined}>
        {Math.round(pair.combined_score)}%
      </span>
      <div className="dup-pair-docs">
        <DupSide doc={pair.doc_a} onOpen={onOpen} onDelete={onDelete} />
        <DupSide doc={pair.doc_b} onOpen={onOpen} onDelete={onDelete} />
      </div>
    </div>
  );
}
