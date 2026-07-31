import { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { Button } from "../../components/ui/Button";
import { DuplicatePairCard } from "../../components/documents/DuplicatePairCard";
import { useT } from "../../i18n";
import { createTask, deleteDocument, listDuplicatePairs, listTasks, runTask } from "../../api/documents";
import type { Document, DuplicatePair } from "../../types";

const PAGE_SIZE = 30;

interface Props {
  onOpen: (doc: Document) => void;
}

/** Poll the just-started task until it stops running, so the scan button's
 *  spinner reflects real completion instead of a guessed delay. Bounded so a
 *  very large first-time scan doesn't spin the button forever. */
async function waitForTask(taskId: number, maxAttempts = 40, intervalMs = 1500): Promise<void> {
  for (let i = 0; i < maxAttempts; i++) {
    await new Promise((r) => setTimeout(r, intervalMs));
    try {
      const tasks = await listTasks();
      const task = tasks.find((t) => t.id === taskId);
      if (!task || task.status !== "running") return;
    } catch {
      return;
    }
  }
}

export function HomePageDuplicatesResults({ onOpen }: Props) {
  const { t } = useT();
  const [pairs, setPairs] = useState<DuplicatePair[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);

  const load = useCallback(async (offset: number, append = false) => {
    if (!append) setLoading(true);
    try {
      const res = await listDuplicatePairs({ limit: PAGE_SIZE, offset });
      setPairs((prev) => (append ? [...prev, ...res.items] : res.items));
      setTotal(res.total);
    } catch {
      /* ignore */
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(0); }, [load]);

  useEffect(() => {
    const handler = () => load(0);
    window.addEventListener("docintell:library-changed", handler);
    return () => window.removeEventListener("docintell:library-changed", handler);
  }, [load]);

  const handleScan = async () => {
    setScanning(true);
    try {
      const task = await createTask({ task_type: "find_duplicates", title: t.duplicates.scan });
      await runTask(task.id);
      await waitForTask(task.id);
      await load(0);
    } finally {
      setScanning(false);
    }
  };

  const handleDelete = async (docId: number) => {
    try {
      await deleteDocument(docId);
      setPairs((prev) => prev.filter((p) => p.doc_a.id !== docId && p.doc_b.id !== docId));
      setTotal((prev) => Math.max(0, prev - 1));
      window.dispatchEvent(new CustomEvent("docintell:library-changed"));
    } catch {
      /* ignore */
    }
  };

  if (loading) {
    return (
      <div className="dup-list">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="skeleton" style={{ height: 220, borderRadius: 12 }} />
        ))}
      </div>
    );
  }

  if (pairs.length === 0) {
    return (
      <div className="empty-state">
        <div className="empty-state-icon">🧩</div>
        <h2 className="empty-state-title">{t.duplicates.empty}</h2>
        <p className="empty-state-hint text-muted">{t.duplicates.emptyHint}</p>
        <Button variant="primary" onClick={handleScan} loading={scanning} icon={<RefreshCw size={16} />}>
          {t.duplicates.scan}
        </Button>
      </div>
    );
  }

  return (
    <div className="dup-page">
      <div className="dup-toolbar">
        <Button variant="ghost" size="sm" onClick={handleScan} loading={scanning} icon={<RefreshCw size={14} />}>
          {t.duplicates.scan}
        </Button>
      </div>
      <div className="dup-list">
        {pairs.map((pair) => (
          <DuplicatePairCard key={pair.id} pair={pair} onOpen={onOpen} onDelete={handleDelete} />
        ))}
      </div>
      {pairs.length < total && (
        <div className="dup-load-more">
          <Button variant="secondary" size="sm" onClick={() => load(pairs.length, true)}>
            {t.duplicates.loadMore}
          </Button>
        </div>
      )}
    </div>
  );
}
