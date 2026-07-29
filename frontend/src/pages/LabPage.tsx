import { useRef, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  ArrowLeft, ZoomIn, ZoomOut, Maximize, Play, Scale,
  Terminal, Scissors, Check, RotateCcw, RotateCw,
} from "lucide-react";
import { Button } from "../components/ui/Button";
import { useT } from "../i18n";
import { formatFileSize } from "./lab/labUtils";
import { useLogs } from "./lab/useLogs";
import { usePanelResize } from "./lab/usePanelResize";
import { useImageTransform } from "./lab/useImageTransform";
import { useLabExperiments } from "./lab/useLabExperiments";
import { useFloatingModal } from "./lab/useFloatingModal";
import { useLabKeyboard } from "./lab/useLabKeyboard";
import { useImageEdit } from "../hooks/useImageEdit";
import { ResultsList } from "./lab/ResultsList";
import { JudgePanel } from "./lab/JudgePanel";
import { FloatingTextModal } from "./lab/FloatingTextModal";
import "./LabPage.css";

export function LabPage() {
  const { t, lang } = useT();
  const lab = t.lab;
  const { id } = useParams();
  const docId = Number(id);
  const navigate = useNavigate();

  // ── Image canvas refs ─────────────────────────────────────────────────────────
  const canvasRef = useRef<HTMLDivElement>(null);
  const imgRef = useRef<HTMLImageElement>(null);

  // ── Crop mode (lifted here so it can be passed to both useImageTransform and useImageEdit) ──
  const [cropMode, setCropMode] = useState(false);

  const { logs, showLogs, setShowLogs, addLog, clearLogs, logsEndRef } = useLogs();

  // ── Document, providers, OCR/vision results, judge ───────────────────────────
  const {
    doc, methods,
    visionProviders, textAnalysisProviders, premiumProviders,
    results, sourceText, bestLabels,
    runningOcr, runningVision,
    savingId, savedId,
    judgeProviders, setJudgeProviders, judgingIds, judgeResults, judgeErrors,
    handleOcr, handleVision, handleTextAnalysis,
    handleSave, handleSaveJudge, handleJudge,
    handleFieldRemove, removeResult,
  } = useLabExperiments({ docId, lang, failedLabel: lab.failed, onLog: addLog });

  // ── Zoom / Pan ─────────────────────────────────────────────────────────────────
  const isPdf = doc?.mime_type === "application/pdf" || !!doc?.filename.toLowerCase().endsWith(".pdf");
  const {
    zoom, pan, zoomRef, zoomAround, handleImgLoad, handleZoomReset, armAutoFit, onCanvasMouseDown,
  } = useImageTransform({ canvasRef, imgRef, cropMode, isPdf, resetKey: id });

  // ── Image editing (resize / quality / rotation / crop / preview / apply) ──────
  const imageEdit = useImageEdit({
    docId, isPdf, zoomRef, imgRef, armAutoFit,
    cropMode, setCropMode,
    onLog: addLog,
  });

  // ── Panel resize ─────────────────────────────────────────────────────────────
  const { panelWidth, onResizerDown } = usePanelResize();

  // ── Floating text modal ──────────────────────────────────────────────────────
  const { expandedResult, modalPos, openResult, closeModal, onModalDragStart } = useFloatingModal();

  useLabKeyboard({
    isPdf, cropMode, setCropMode, imageEdit, zoomAround, handleZoomReset,
    onExit: () => navigate("/"),
  });

  const downloadUrl = `/api/documents/${docId}/download?inline=1`;
  const imgSrc = imageEdit.previewResult
    ? `data:image/jpeg;base64,${imageEdit.previewResult.image_b64}`
    : `${downloadUrl}&v=${imageEdit.imgVersion}`;

  return (
    <div className="lab">
      {/* Top bar */}
      <header className="lab-topbar">
        <Button variant="ghost" size="sm" icon={<ArrowLeft size={15} />} onClick={() => navigate("/")}>
          {lab.back}
        </Button>
        <div className="lab-title">
          <span className="lab-title-main">{lab.title}</span>
          <span className="lab-title-sub">{doc?.filename ?? ""}</span>
        </div>
      </header>

      <div className="lab-body" style={{ gridTemplateColumns: `1fr 6px ${panelWidth}px` }}>
        {/* Left — document */}
        <div className="lab-doc">
          <div className="lab-doc-toolbar">
            <button className="icon-btn" title={`${lab.zoomOut} (−)`} onClick={() => zoomAround(1 / 1.25)}>
              <ZoomOut size={16} />
            </button>
            <span className="text-xs text-muted" style={{ minWidth: 42, textAlign: "center" }}>
              {Math.round(zoom * 100)}%
            </span>
            <button className="icon-btn" title={`${lab.zoomIn} (+)`} onClick={() => zoomAround(1.25)}>
              <ZoomIn size={16} />
            </button>
            <button className="icon-btn" title={`${lab.resetZoom} (Space)`} onClick={handleZoomReset}>
              <Maximize size={16} />
            </button>
            {!isPdf && (
              <>
                <div className="lab-toolbar-sep" />
                <button
                  className={`icon-btn${cropMode ? " active" : ""}`}
                  title={cropMode ? lab.cropClear : `${lab.cropTool} — ${lab.cropHint}`}
                  onClick={() => { setCropMode(m => !m); if (cropMode) imageEdit.setCropRect(null); }}
                >
                  <Scissors size={16} />
                </button>
              </>
            )}
            {imageEdit.imageInfo && (
              <span className="lab-img-info text-xs text-muted">
                {imageEdit.previewResult
                  ? `${imageEdit.previewResult.width}×${imageEdit.previewResult.height} · ${formatFileSize(imageEdit.previewResult.file_size)}`
                  : `${imageEdit.imageInfo.width}×${imageEdit.imageInfo.height} · ${formatFileSize(imageEdit.imageInfo.file_size)}`
                }
              </span>
            )}
            {imageEdit.isPreviewing && (
              <span className="lab-preview-badge lab-preview-badge--loading">{lab.previewTag}</span>
            )}
            {imageEdit.previewResult && !imageEdit.isPreviewing && (
              <span className="lab-preview-badge">{lab.previewTag}</span>
            )}
          </div>

          {!isPdf && (
            <div className="lab-doc-toolbar2">
              <span className="lab-tool2-label text-xs">{lab.resize}</span>
              <select
                className="lab-select2"
                value={String(imageEdit.outputScale)}
                onChange={e => imageEdit.setOutputScale(Number(e.target.value))}
              >
                <option value="1">100% — {lab.original}</option>
                <option value="0.75">75%</option>
                <option value="0.5">50% — ÷2</option>
                <option value="0.25">25% — ÷4</option>
                <option value="0.1">10% — ÷10</option>
              </select>
              {imageEdit.imageInfo?.can_adjust_quality && (
                <>
                  <div className="lab-toolbar-sep" />
                  <span className="lab-tool2-label text-xs">{lab.quality}</span>
                  <input
                    type="range" min="10" max="95" step="5"
                    value={imageEdit.outputQuality}
                    onChange={e => imageEdit.setOutputQuality(Number(e.target.value))}
                    className="lab-slider2"
                  />
                  <span className="text-xs" style={{ minWidth: 22, textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                    {imageEdit.outputQuality}
                  </span>
                </>
              )}
              <div className="lab-toolbar-sep" />
              <button
                className="icon-btn"
                title={`${lab.rotateLeft} (←)`}
                onClick={() => imageEdit.setOutputRotation(r => (r - 90 + 360) % 360)}
              >
                <RotateCcw size={15} />
              </button>
              {imageEdit.outputRotation !== 0 && (
                <span className="text-xs text-muted" style={{ minWidth: 30, textAlign: "center" }}>
                  {imageEdit.outputRotation}°
                </span>
              )}
              <button
                className="icon-btn"
                title={`${lab.rotateRight} (→)`}
                onClick={() => imageEdit.setOutputRotation(r => (r + 90) % 360)}
              >
                <RotateCw size={15} />
              </button>
              {cropMode && imageEdit.cropRect && imageEdit.cropRect.w > 0 && (
                <>
                  <div className="lab-toolbar-sep" />
                  <span className="text-xs text-muted">
                    {lab.cropSelected}: {imageEdit.cropRect.w}×{imageEdit.cropRect.h}
                  </span>
                </>
              )}
              {(imageEdit.hasTransformChange || !!imageEdit.previewResult) && (
                <div style={{ marginLeft: "auto", display: "flex", gap: 6, alignItems: "center" }}>
                  <Button
                    variant="ghost" size="sm"
                    title={`${lab.cancelEdit} (Esc)`}
                    onClick={imageEdit.handleCancel}
                    disabled={imageEdit.isApplying}
                  >
                    {lab.cancelEdit}
                  </Button>
                  <Button
                    variant="primary" size="sm"
                    icon={<Check size={13} />}
                    loading={imageEdit.isApplying}
                    title={`${imageEdit.applyDone ? lab.applyDone : lab.applyBtn} (Enter)`}
                    onClick={imageEdit.handleApply}
                  >
                    {imageEdit.applyDone ? lab.applyDone : lab.applyBtn}
                  </Button>
                </div>
              )}
            </div>
          )}

          <div
            className="lab-doc-canvas"
            ref={canvasRef}
            onMouseDown={onCanvasMouseDown}
            style={{ cursor: cropMode ? "crosshair" : "grab" }}
          >
            {isPdf ? (
              <iframe src={downloadUrl} title={doc?.filename} className="lab-doc-pdf" />
            ) : (
              <div
                className="lab-doc-viewer"
                style={{
                  transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                  transformOrigin: "0 0",
                }}
              >
                <div className="lab-img-container">
                  <img
                    ref={imgRef}
                    src={imgSrc}
                    alt={doc?.filename}
                    className="lab-doc-img"
                    onLoad={handleImgLoad}
                    draggable={false}
                  />
                  {cropMode && !imageEdit.previewResult && (
                    <div
                      className="lab-crop-overlay"
                      ref={imageEdit.cropOverlayRef}
                      onMouseDown={imageEdit.onCropOverlayMouseDown}
                    >
                      {imageEdit.cropRect && imageEdit.cropRect.w > 0 && imageEdit.cropRect.h > 0 && (
                        <div
                          className="lab-crop-selection"
                          style={{
                            left: imageEdit.cropRect.x,
                            top: imageEdit.cropRect.y,
                            width: imageEdit.cropRect.w,
                            height: imageEdit.cropRect.h,
                          }}
                        >
                          <span className="lab-crop-label">
                            {imageEdit.cropRect.w}×{imageEdit.cropRect.h}
                          </span>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Drag handle */}
        <div className="lab-resizer" onMouseDown={onResizerDown} />

        {/* Right — experiments */}
        <aside className="lab-panel">
          <div style={{ display: "flex", alignItems: "flex-start", gap: 8, marginBottom: 16 }}>
            <p className="lab-subtitle" style={{ flex: 1, margin: 0 }}>{lab.subtitle}</p>
            <button
              className={`lab-logs-btn${showLogs ? " active" : ""}`}
              onClick={() => setShowLogs(s => !s)}
              title={lab.logs}
            >
              <Terminal size={13} />
              {logs.length > 0 && <span className="lab-logs-count">{logs.length}</span>}
            </button>
          </div>

          {/* Log panel */}
          {showLogs && (
            <div className="lab-logs-panel">
              <div className="lab-logs-header">
                <span>{lab.logs}</span>
                <button className="lab-logs-clear" onClick={clearLogs}>{lab.clearLogs}</button>
              </div>
              <div className="lab-logs-body">
                {logs.length === 0 ? (
                  <span className="lab-logs-empty">—</span>
                ) : (
                  logs.map(l => (
                    <div key={l.id} className={`lab-log-line ${l.kind}`}>
                      <span className="lab-log-ts">{l.ts}</span>
                      <span className="lab-log-msg">{l.msg}</span>
                    </div>
                  ))
                )}
                <div ref={logsEndRef} />
              </div>
            </div>
          )}

          {/* Local OCR */}
          <section className="lab-section">
            <h3 className="lab-section-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
              {lab.localOcr}
              {methods?.worker_reachable && (
                <span className="status-dot done pulse" title="Compute-сервис доступен" style={{ marginTop: 1 }} />
              )}
            </h3>
            <div className="lab-actions-row">
              {(methods?.ocr_methods ?? ["tesseract"]).map(m => (
                <Button
                  key={m}
                  variant="secondary"
                  size="sm"
                  icon={<Play size={13} />}
                  loading={runningOcr.has(m)}
                  onClick={() => handleOcr(m)}
                >
                  {m}
                </Button>
              ))}
            </div>
            {methods && !methods.worker_available && (
              <p className="text-xs text-muted" style={{ marginTop: 6 }}>
                {methods.worker_reachable ? lab.workerNoEasyocr : lab.workerOffline}
              </p>
            )}
          </section>

          {/* Vision OCR */}
          <section className="lab-section">
            <h3 className="lab-section-title">{lab.visionOcr}</h3>
            {visionProviders.length === 0 ? (
              <p className="text-xs text-muted">{lab.noVisionProviders}</p>
            ) : (
              <div className="lab-provider-list">
                {visionProviders.map(p => (
                  <div key={p.id} className="lab-provider-row">
                    <span className="lab-provider-name">{p.name}</span>
                    <Button
                      variant="secondary" size="sm"
                      icon={<Play size={13} />}
                      loading={runningVision.has(p.id)}
                      onClick={() => handleVision(p)}
                    >
                      {lab.run}
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="lab-section">
            <h3 className="lab-section-title">{lab.textAnalysis}</h3>
            <p className="text-xs text-muted" style={{ marginBottom: 6 }}>{lab.textAnalysisHint}</p>
            <div className="lab-provider-list">
              {textAnalysisProviders.map(p => (
                <div key={p.id} className="lab-provider-row">
                  <span className="lab-provider-name">{p.name}</span>
                  <Button
                    variant="secondary" size="sm" icon={<Play size={13} />}
                    loading={runningVision.has(p.id)}
                    disabled={!sourceText.trim()}
                    onClick={() => handleTextAnalysis(p)}
                  >
                    {lab.run}
                  </Button>
                </div>
              ))}
            </div>
          </section>

          {/* Results */}
          <section className="lab-section">
            <h3 className="lab-section-title">{t.recognizedText}</h3>
            <ResultsList
              results={results}
              bestLabels={bestLabels}
              savingId={savingId}
              savedId={savedId}
              onSave={handleSave}
              onExpand={openResult}
              onRemove={removeResult}
              onFieldRemove={handleFieldRemove}
            />
          </section>

          {/* Judge */}
          <section className="lab-section">
            <h3 className="lab-section-title"><Scale size={14} /> {lab.judge}</h3>
            <JudgePanel
              premiumProviders={premiumProviders}
              judgeProviders={judgeProviders}
              setJudgeProviders={setJudgeProviders}
              judgingIds={judgingIds}
              judgeResults={judgeResults}
              judgeErrors={judgeErrors}
              resultsCount={results.length}
              savingId={savingId}
              savedId={savedId}
              onJudge={handleJudge}
              onSaveJudge={handleSaveJudge}
            />
          </section>
        </aside>
      </div>

      {/* Floating text modal */}
      {expandedResult && (
        <FloatingTextModal
          result={expandedResult}
          pos={modalPos}
          savingId={savingId}
          savedId={savedId}
          onDragStart={onModalDragStart}
          onSave={handleSave}
          onClose={closeModal}
        />
      )}
    </div>
  );
}
