import { useState, useEffect, useRef } from "react";
import { RefreshCw, RotateCcw, HardDriveDownload, Download, Upload, Trash2 } from "lucide-react";
import { Button } from "../../ui/Button";
import { useT } from "../../../i18n";
import {
  listBackups, createBackup, restoreBackup, getBackupKeep, updateBackupKeep,
  backupDownloadUrl, uploadBackup, deleteBackup,
} from "../../../api/documents";
import type { BackupInfo } from "../../../types";

function fmtSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function BackupTab() {
  const { t } = useT();
  const b = t.admin.backup;
  const [backups, setBackups] = useState<BackupInfo[]>([]);
  const [loading, setLoading] = useState(false);
  const [creating, setCreating] = useState(false);
  const [restoring, setRestoring] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const [msg, setMsg] = useState("");
  const [keep, setKeep] = useState("2");
  const [keepRange, setKeepRange] = useState({ min: 1, max: 30 });
  const [savingKeep, setSavingKeep] = useState(false);

  const load = () => {
    setLoading(true);
    listBackups().then(setBackups).catch(() => {}).finally(() => setLoading(false));
  };
  useEffect(() => {
    load();
    getBackupKeep()
      .then(res => { setKeep(String(res.keep)); setKeepRange({ min: res.min, max: res.max }); })
      .catch(() => {});
  }, []);

  const flash = (text: string) => { setMsg(text); setTimeout(() => setMsg(""), 5000); };

  const handleCreate = async () => {
    setCreating(true);
    try {
      const res = await createBackup();
      flash(res.created);
      load();
    } catch (e: unknown) {
      flash(e instanceof Error ? e.message : t.error);
    } finally {
      setCreating(false);
    }
  };

  const handleSaveKeep = async () => {
    const val = parseInt(keep, 10);
    if (!val || val < keepRange.min || val > keepRange.max) return;
    setSavingKeep(true);
    try {
      await updateBackupKeep(val);
      flash(b.keepSaved.replace("{{n}}", String(val)));
    } catch (e: unknown) {
      flash(e instanceof Error ? e.message : t.error);
    } finally {
      setSavingKeep(false);
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // allow re-selecting the same file
    if (!file) return;
    setUploading(true);
    try {
      const res = await uploadBackup(file);
      flash(b.uploaded.replace("{{name}}", res.created));
      load();
    } catch (err: unknown) {
      flash(err instanceof Error ? err.message : t.error);
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (name: string) => {
    if (!window.confirm(b.deleteConfirm.replace("{{name}}", name))) return;
    setDeleting(name);
    try {
      await deleteBackup(name);
      flash(b.deleted.replace("{{name}}", name));
      load();
    } catch (e: unknown) {
      flash(e instanceof Error ? e.message : t.error);
    } finally {
      setDeleting(null);
    }
  };

  const handleRestore = async (name: string) => {
    if (!window.confirm(b.confirm.replace("{{name}}", name))) return;
    setRestoring(name);
    try {
      await restoreBackup(name);
      flash(b.restored.replace("{{name}}", name));
    } catch (e: unknown) {
      flash(e instanceof Error ? e.message : t.error);
    } finally {
      setRestoring(null);
    }
  };

  return (
    <div className="admin-section">
      <h3 className="admin-section-title">{b.title}</h3>
      <p className="text-xs text-muted" style={{ marginBottom: 12 }}>{b.hint}</p>

      <div className="provider-item" style={{ marginBottom: 12 }}>
        <div style={{ flex: 1 }}>
          <span className="provider-name">{b.keepLabel}</span>
          <p className="text-xs text-muted" style={{ marginTop: 2 }}>{b.keepHint}</p>
        </div>
        <input
          type="number"
          min={keepRange.min}
          max={keepRange.max}
          value={keep}
          onChange={e => setKeep(e.target.value)}
          style={{ width: 60 }}
        />
        <Button variant="secondary" size="sm" loading={savingKeep} onClick={handleSaveKeep}>
          {b.keepSave}
        </Button>
      </div>

      <div className="admin-actions" style={{ marginBottom: 12 }}>
        <Button variant="secondary" icon={<RefreshCw size={15} />} loading={loading} onClick={load}>
          {b.refresh}
        </Button>
        <Button variant="primary" icon={<HardDriveDownload size={15} />} loading={creating} disabled={restoring !== null} onClick={handleCreate}>
          {b.create}
        </Button>
        <Button variant="secondary" icon={<Upload size={15} />} loading={uploading} disabled={restoring !== null} onClick={() => fileInput.current?.click()}>
          {b.upload}
        </Button>
        <input ref={fileInput} type="file" hidden onChange={handleUpload} />
      </div>

      {msg && <p className="admin-msg">{msg}</p>}

      {backups.length === 0 ? (
        <p className="text-sm text-muted">{b.empty}</p>
      ) : (
        <ul className="backup-list">
          {backups.map((bk) => (
            <li key={bk.name} className="backup-row">
              <div className="backup-meta">
                <span className="backup-name">{bk.name}</span>
                <span className="text-xs text-muted">
                  {new Date(bk.modified).toLocaleString()} · {fmtSize(bk.size)}
                </span>
              </div>
              <div className="backup-actions">
                <Button
                  variant="secondary"
                  size="sm"
                  icon={<Download size={14} />}
                  onClick={() => { window.location.href = backupDownloadUrl(bk.name); }}
                >
                  {b.download}
                </Button>
                <Button
                  variant="danger"
                  size="sm"
                  icon={<RotateCcw size={14} />}
                  loading={restoring === bk.name}
                  disabled={restoring !== null}
                  onClick={() => handleRestore(bk.name)}
                >
                  {b.restore}
                </Button>
                {bk.name.includes(".uploaded-") && (
                  <Button
                    variant="secondary"
                    size="sm"
                    icon={<Trash2 size={14} />}
                    loading={deleting === bk.name}
                    disabled={deleting !== null || restoring !== null}
                    onClick={() => handleDelete(bk.name)}
                  >
                    {b.delete}
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
