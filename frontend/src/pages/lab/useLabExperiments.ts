import { useEffect, useMemo, useState } from "react";
import {
  getDocument, getLabMethods, listProviders,
  runLabOcr, runLabVision, runLabTextAnalysis, runLabJudge, saveLabResult,
} from "../../api/documents";
import type { Document, AIProvider, LabMethods, LabResult, LabJudgeResult } from "../../types";
import { formatMs, uid } from "./labUtils";

interface Options {
  docId: number;
  /** UI language, forwarded to the judge so its verdict is written in it. */
  lang: string;
  /** Localised "failed" word used in the placeholder result text. */
  failedLabel: string;
  onLog: (msg: string, kind?: "ok" | "err") => void;
}

/** Field-chip key → the `LabResult.fields` keys it covers. */
const FIELD_KEY_MAP: Record<string, string[]> = {
  type: ["document_type"],
  date: ["document_date"],
  person: ["person_first_name", "person_last_name"],
  org: ["organization"],
  amount: ["amount", "amount_currency"],
  lang: ["language"],
  tags: ["tags"],
};

/**
 * Everything the OCR Lab experiments panel runs on: the document + provider
 * catalogue, the accumulated OCR/vision results, and the judge.
 * Extracted from `LabPage.tsx`, which keeps only layout and image editing.
 */
export function useLabExperiments({ docId, lang, failedLabel, onLog }: Options) {
  const [doc, setDoc] = useState<Document | null>(null);
  const [methods, setMethods] = useState<LabMethods | null>(null);
  const [providers, setProviders] = useState<AIProvider[]>([]);
  const [results, setResults] = useState<LabResult[]>([]);

  const [runningOcr, setRunningOcr] = useState<Set<string>>(new Set());
  const [runningVision, setRunningVision] = useState<Set<number>>(new Set());

  const [judgeProviders, setJudgeProviders] = useState<number[]>([]);
  const [judgingIds, setJudgingIds] = useState<number[]>([]);
  const [judgeResults, setJudgeResults] = useState<Record<number, LabJudgeResult>>({});
  const [judgeErrors, setJudgeErrors] = useState<Record<number, string>>({});

  const [savingId, setSavingId] = useState<string | null>(null);
  const [savedId, setSavedId] = useState<string | null>(null);

  useEffect(() => {
    if (!docId) return;
    getDocument(docId).then(setDoc).catch(() => {});
    getLabMethods().then(setMethods).catch(() => {});
    listProviders().then(setProviders).catch(() => {});
  }, [docId]);

  const visionProviders = useMemo(
    () => providers.filter(
      p => p.enabled
        && (p.task_type === "vision" || p.task_type === "both")
        && p.capabilities?.vision,
    ),
    [providers],
  );

  const textAnalysisProviders = useMemo(
    () => providers.filter(p => p.enabled && p.capabilities?.text && p.capabilities?.analysis),
    [providers],
  );

  const premiumProviders = useMemo(
    () => providers.filter(p => p.enabled && p.task_type === "premium"),
    [providers],
  );

  const bestLabels = useMemo(
    () => new Set(Object.values(judgeResults).map(r => r.best)),
    [judgeResults],
  );

  useEffect(() => {
    if (judgeProviders.length === 0 && premiumProviders.length > 0) {
      setJudgeProviders(premiumProviders.filter(p => p.enabled).map(p => p.id));
    }
  }, [premiumProviders]); // eslint-disable-line react-hooks/exhaustive-deps

  /** Text the text-only analysis runs on: newest result, else the saved OCR text. */
  const sourceText = results[results.length - 1]?.text || doc?.ocr_text || "";

  const upsert = (r: LabResult) =>
    setResults(prev => [...prev.filter(p => p.label !== r.label), r]);

  const removeResult = (id: string) => setResults(prev => prev.filter(x => x.id !== id));

  const handleFieldRemove = (resultId: string, fieldKey: string) => {
    setResults(prev => prev.map(r => {
      if (r.id !== resultId || !r.fields) return r;
      const next = { ...r.fields };
      for (const k of FIELD_KEY_MAP[fieldKey] ?? [fieldKey]) delete (next as Record<string, unknown>)[k];
      return { ...r, fields: next };
    }));
  };

  const handleOcr = async (method: string) => {
    setRunningOcr(prev => new Set(prev).add(method));
    onLog(`→ OCR [${method}]`);
    try {
      const res = await runLabOcr(docId, method);
      upsert({ id: uid(), kind: "ocr", label: method, text: res.text, ms: res.ms, fields: res.fields || undefined });
      onLog(`← OCR [${method}]: ${res.text.length} chars · ${formatMs(res.ms)}`, "ok");
    } catch (e) {
      upsert({ id: uid(), kind: "ocr", label: method, text: `⚠️ ${failedLabel}: ${(e as Error).message}`, ms: 0 });
      onLog(`✗ OCR [${method}]: ${(e as Error).message}`, "err");
    } finally {
      setRunningOcr(prev => { const s = new Set(prev); s.delete(method); return s; });
    }
  };

  const handleVision = async (p: AIProvider) => {
    setRunningVision(prev => new Set(prev).add(p.id));
    onLog(`→ Vision [${p.name}]`);
    try {
      const res = await runLabVision(docId, p.id);
      upsert({
        id: uid(), kind: "vision", label: p.name, providerId: p.id,
        providerModel: res.model_name || p.model || undefined,
        text: res.text, ms: res.ms, cost: res.cost,
        tokens_in: res.tokens_in, tokens_out: res.tokens_out,
        fields: res.fields || undefined,
      });
      const costStr = res.cost != null && res.cost > 0 ? ` · $${res.cost.toFixed(5)}` : "";
      const tokStr = res.tokens_in ? ` · ${res.tokens_in}+${res.tokens_out} tok` : "";
      onLog(`← Vision [${p.name}]: ${res.text.length} chars · ${formatMs(res.ms)}${tokStr}${costStr}`, "ok");
    } catch (e) {
      upsert({ id: uid(), kind: "vision", label: p.name, providerId: p.id, text: `⚠️ ${failedLabel}: ${(e as Error).message}`, ms: 0 });
      onLog(`✗ Vision [${p.name}]: ${(e as Error).message}`, "err");
    } finally {
      setRunningVision(prev => { const s = new Set(prev); s.delete(p.id); return s; });
    }
  };

  const handleTextAnalysis = async (p: AIProvider) => {
    if (!sourceText.trim()) return;
    setRunningVision(prev => new Set(prev).add(p.id));
    onLog(`→ Text analysis [${p.name}]`);
    try {
      const res = await runLabTextAnalysis(docId, p.id, sourceText);
      upsert({
        id: uid(), kind: "vision", label: `${p.name} · text`, providerId: p.id,
        providerModel: res.model_name || p.model || undefined,
        text: sourceText, ms: res.ms, cost: res.cost,
        tokens_in: res.tokens_in, tokens_out: res.tokens_out,
        fields: res.fields || undefined,
      });
      onLog(`← Text analysis [${p.name}]: ${formatMs(res.ms)}`, "ok");
    } catch (e) {
      onLog(`✕ Text analysis [${p.name}]: ${(e as Error).message}`, "err");
    } finally {
      setRunningVision(prev => { const next = new Set(prev); next.delete(p.id); return next; });
    }
  };

  const handleSave = async (r: LabResult) => {
    setSavingId(r.id);
    setSavedId(null);
    const modelLabel = [r.label, r.providerModel].filter(Boolean).join(" · ");
    try {
      await saveLabResult({ doc_id: docId, text: r.text, fields: r.fields, model_name: modelLabel });
      setSavedId(r.id);
      onLog(`✓ Saved [${r.label}] to document`, "ok");
      setTimeout(() => setSavedId(id => id === r.id ? null : id), 2500);
    } catch (e) {
      onLog(`✗ Save [${r.label}]: ${(e as Error).message}`, "err");
    } finally {
      setSavingId(id => id === r.id ? null : id);
    }
  };

  const handleSaveJudge = async (providerId: number, providerName: string, result: LabJudgeResult) => {
    const fakeId = `judge-${providerId}`;
    setSavingId(fakeId);
    setSavedId(null);
    try {
      const bestText = results.find(r => r.label === result.best)?.text ?? "";
      await saveLabResult({ doc_id: docId, text: result.corrected || bestText, fields: result.fields, model_name: `Judge: ${providerName}` });
      setSavedId(fakeId);
      onLog(`✓ Saved judge [${providerName}] corrected text to document`, "ok");
      setTimeout(() => setSavedId(id => id === fakeId ? null : id), 2500);
    } catch (e) {
      onLog(`✗ Save judge [${providerName}]: ${(e as Error).message}`, "err");
    } finally {
      setSavingId(id => id === fakeId ? null : id);
    }
  };

  const handleJudge = async () => {
    const toRun = judgeProviders.filter(id => premiumProviders.some(p => p.id === id));
    if (toRun.length === 0 || results.length < 2) return;
    setJudgingIds(toRun);
    setJudgeErrors({});
    setJudgeResults(prev => {
      const next = { ...prev };
      toRun.forEach(id => delete next[id]);
      return next;
    });

    await Promise.all(toRun.map(async (providerId) => {
      const provider = premiumProviders.find(p => p.id === providerId)!;
      const hasVision = provider.capabilities?.vision ?? false;
      onLog(`→ Judge [${provider.name}]${hasVision ? " +image" : ""} on ${results.length} candidates`);
      try {
        const res = await runLabJudge({
          doc_id: docId,
          provider_id: providerId,
          use_image: hasVision,
          language: lang,
          candidates: results.map(r => ({ label: r.label, text: r.text })),
        });
        setJudgeResults(prev => ({ ...prev, [providerId]: res }));
        const costStr = res.cost > 0 ? ` · $${res.cost.toFixed(5)}` : "";
        onLog(`← Judge [${provider.name}]: best="${res.best}" · ${formatMs(res.ms)}${costStr}`, "ok");
      } catch (e) {
        setJudgeErrors(prev => ({ ...prev, [providerId]: (e as Error).message }));
        onLog(`✗ Judge [${provider.name}]: ${(e as Error).message}`, "err");
      } finally {
        setJudgingIds(prev => prev.filter(id => id !== providerId));
      }
    }));
  };

  return {
    doc, methods,
    visionProviders, textAnalysisProviders, premiumProviders,
    results, sourceText, bestLabels,
    runningOcr, runningVision,
    savingId, savedId,
    judgeProviders, setJudgeProviders, judgingIds, judgeResults, judgeErrors,
    handleOcr, handleVision, handleTextAnalysis,
    handleSave, handleSaveJudge, handleJudge,
    handleFieldRemove, removeResult,
  };
}
