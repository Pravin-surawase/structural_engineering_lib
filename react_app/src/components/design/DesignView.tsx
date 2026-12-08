/**
 * DesignView - Compact single beam design with live 3D preview.
 *
 * Responsive workbench: common inputs, 3D review, truthful results, and
 * contextual advanced actions.
 */
import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Calculator, CheckCircle, AlertCircle, Loader2, ChevronDown, ChevronRight, Shield, Lightbulb, Download, FileText, Ruler, ChevronUp, RotateCcw, ArrowRight, Activity } from "lucide-react";
import { useExportBBS, useExportDXF, useExportReport } from "../../hooks/useExport";
import { useLoadAnalysis } from "../../hooks/useLoadAnalysis";
import type { LoadAnalysisRequest, LoadAnalysisResponse } from "../../api/client";
import type { BeamCrackWidthParams, BeamDesignResponse } from "../../api/client";
import { governingUtilization } from "../../api/client";
import { useDesignStore } from "../../store/designStore";
import { useLiveDesign } from "../../hooks/useLiveDesign";
import { useCodeChecks, useRebarSuggestions } from "../../hooks/useInsights";
import type { CheckDetail, SuggestionItem } from "../../hooks/useInsights";
import { ConnectionStatus } from "../ui/ConnectionStatus";
import { Viewport3D } from "../viewport/Viewport3D";
import { WorkflowHint } from "../ui/WorkflowHint";
import { ParetoPanel } from "./ParetoPanel";
import { resolveComparisonDepthOffsetMm } from "./comparisonDepth";
import { formatPercent, formatRatio, formatSignedRatio, getTrustPresentation } from "../../utils/trustPresentation";
import { WorkbenchHeader } from "../workbench/WorkbenchHeader";
import { WorkbenchShell } from "../workbench/WorkbenchShell";
import { ResultLifecycleBadge } from "../workbench/ResultLifecycleBadge";
import { CatalogBeamInputPanel } from "../../features/catalog/CatalogBeamInputPanel";
import type { CatalogBeamTransportName } from "../../features/catalog/types";

/** Collapsible accordion section */
function AccordionSection({ title, children, defaultOpen = true }: { title: string; children: React.ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="rounded-xl bg-white/[0.03] border border-white/8">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-3.5 py-2.5 text-xs font-semibold text-white/70 hover:text-white/90 transition-colors"
      >
        {title}
        {open ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
      </button>
      {open && <div className="px-3.5 pb-3.5 grid grid-cols-2 gap-2.5">{children}</div>}
    </div>
  );
}

export interface DesignViewProps {
  inputMode?: "manual" | "catalog";
}

export function DesignView({ inputMode = "manual" }: DesignViewProps) {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { inputs, length } = useDesignStore();
  const [autoDesign, setAutoDesign] = useState(true);
  const [resultsCollapsed, setResultsCollapsed] = useState(false);
  const [showExportMenu, setShowExportMenu] = useState(false);
  const [showCompare, setShowCompare] = useState(false);
  const [loadCalcEnabled, setLoadCalcEnabled] = useState(false);
  const [loadCalcType, setLoadCalcType] = useState<'udl' | 'point'>('udl');
  const [loadCalcMagnitude, setLoadCalcMagnitude] = useState(20); // kN/m or kN
  const [loadCalcSupport, setLoadCalcSupport] = useState<'simply_supported' | 'cantilever'>('simply_supported');
  const [loadCalcPositionMm, setLoadCalcPositionMm] = useState(length / 2);
  const [loadCalculation, setLoadCalculation] = useState<{
    request: LoadAnalysisRequest;
    result: LoadAnalysisResponse;
  } | null>(null);
  const latestLoadRequest = useRef(0);

  const exportParams = {
    source: "quick-beam" as const,
    width: inputs.width,
    depth: inputs.depth,
    span_length: length,
    clear_cover: inputs.clear_cover ?? 40,
    fck: inputs.fck,
    fy: inputs.fy,
    moment: inputs.moment,
    shear: inputs.shear ?? 0,
    stirrup_dia_mm: inputs.stirrup_dia_mm ?? 8,
    main_bar_dia_mm: inputs.main_bar_dia_mm ?? 20,
    effective_depth: inputs.effective_depth,
  };
  const { mutate: exportBBS, isPending: bbsPending } = useExportBBS();
  const { mutate: exportDXF, isPending: dxfPending } = useExportDXF();
  const { mutate: exportReport, isPending: reportPending } = useExportReport();

  const { state, actions } = useLiveDesign({
    autoDesign,
    enabled: true,
  });
  const { inputErrors } = state;
  const hasInputErrors = Object.values(inputErrors).some(Boolean);
  const visibleResult = hasInputErrors ? null : state.result;
  const trust = visibleResult ? getTrustPresentation(visibleResult) : null;
  const canExport = Boolean(state.exportEligible && trust?.canExport);

  const codeChecks = useCodeChecks();
  const rebarSuggestions = useRebarSuggestions();
  const loadAnalysis = useLoadAnalysis();
  const combinedCase = (inputs.torsion ?? 0) > 0 || Boolean(inputs.include_serviceability);
  const comparisonDepthOffsetMm = resolveComparisonDepthOffsetMm({
    depthMm: inputs.depth,
    // A retained design result may belong to an older input revision. Only its
    // depth is safe to use when the lifecycle confirms it is current.
    effectiveDepthMm: state.resultLifecycle === "current"
      ? state.result?.effective_depth_used ?? inputs.effective_depth
      : inputs.effective_depth,
    clearCoverMm: inputs.clear_cover ?? 40,
    stirrupDiameterMm: inputs.stirrup_dia_mm ?? 8,
    mainBarDiameterMm: inputs.main_bar_dia_mm ?? 20,
  });
  const submittedLoadRequest = loadCalculation?.request;
  const submittedLoad = submittedLoadRequest?.loads[0];
  const loadAnalysisResult = loadCalculation?.result;
  const loadResultMatchesCurrentInputs = Boolean(
    submittedLoadRequest
      && submittedLoad
      && submittedLoadRequest.span_mm === length
      && submittedLoadRequest.support_condition === loadCalcSupport
      && submittedLoad.load_type === loadCalcType
      && submittedLoad.magnitude === loadCalcMagnitude
      && (loadCalcType !== 'point' || submittedLoad.position_mm === loadCalcPositionMm),
  );
  const minimumLoadMoment = loadAnalysisResult?.min_bm_knm;
  // Quick Beam admits only nonnegative sagging moment and has no tension-face
  // or station contract. Do not turn a hogging action into bottom tension steel.
  const cannotTransferLoadResult = minimumLoadMoment !== undefined && minimumLoadMoment < -1e-9;

  const spanMeters = Number((length / 1000).toFixed(2));
  const updateCatalogInput = (
    name: CatalogBeamTransportName,
    value: number | undefined,
  ) => {
    actions.updateInputs({ [name]: value });
  };
  const updateCrackWidthInput = (
    name: keyof BeamCrackWidthParams,
    value: string | number | undefined,
  ) => {
    actions.updateInputs({
      crack_width_params: {
        exposure_class: inputs.crack_width_params?.exposure_class ?? "moderate",
        ...inputs.crack_width_params,
        [name]: value,
      },
    });
  };

  // Auto-trigger code checks + rebar suggestions when design result changes
  useEffect(() => {
    if (!state.result || state.resultLifecycle !== "current") return;
    const r = state.result;
    if (!combinedCase) {
      codeChecks.mutate({
        beam: {
          b_mm: inputs.width,
          D_mm: inputs.depth,
          span_mm: length,
          fck_mpa: inputs.fck,
          fy_mpa: inputs.fy,
          mu_knm: inputs.moment,
          vu_kn: inputs.shear,
        },
        config: r.ast_total ? { ast_mm2: r.ast_total } : null,
      });
    }
    if (r.flexure?.ast_required) {
      rebarSuggestions.mutate({
        ast_required: r.flexure.ast_required,
        ast_provided: r.ast_total,
        b_mm: inputs.width,
        cover_mm: 40,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.result, state.resultLifecycle]);

  return (
    <div className="h-screen pt-14">
      <WorkbenchShell
        header={(
          <WorkbenchHeader
            title="Quick beam design"
            projectName="IS 456:2000 · current input revision shown explicitly"
            primaryAction={(
              <button
                onClick={actions.triggerDesign}
                disabled={state.isDesigning || hasInputErrors}
                className="inline-flex min-h-10 items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {state.isDesigning ? <Loader2 className="h-4 w-4 animate-spin" /> : <Calculator className="h-4 w-4" />}
                {state.isDesigning ? "Calculating…" : state.result ? "Recalculate" : "Design beam"}
              </button>
            )}
            secondaryActions={(
              <>
                <button
                  onClick={() => setShowCompare((visible) => !visible)}
                  disabled={hasInputErrors || !state.exportEligible || combinedCase}
                  title={combinedCase ? "Comparison automation does not carry torsion or serviceability inputs." : undefined}
                  aria-pressed={showCompare}
                  className="rounded-lg border border-white/10 px-3 py-2 text-xs text-zinc-300 hover:bg-white/5 disabled:opacity-40"
                >
                  Compare options
                </button>
                <button
                  onClick={actions.reset}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 px-3 py-2 text-xs text-zinc-300 hover:bg-white/5"
                >
                  <RotateCcw className="h-3.5 w-3.5" /> Reset
                </button>
              </>
            )}
          >
            <ResultLifecycleBadge lifecycle={state.resultLifecycle} />
            <ConnectionStatus
              status={state.connectionStatus}
              latency={state.latency}
              error={state.error}
              onReconnect={actions.reconnect}
              isFallbackActive={state.isFallbackActive}
            />
          </WorkbenchHeader>
        )}
      >
      {searchParams.get("recovery") === "result-required" ? (
        <div
          className="border-b border-amber-400/20 bg-amber-400/10 px-4 py-2 text-sm text-amber-100"
          role="status"
        >
          The saved result is missing or no longer matches these inputs. Review the values and run the design again.
        </div>
      ) : null}
      <div className="grid min-h-full min-w-0 grid-cols-1 lg:grid-cols-[20rem_minmax(0,1fr)]">
      {/* Left: Compact Input Form */}
      <div className="min-w-0 flex flex-col border-b border-white/5 bg-zinc-950 lg:border-r lg:border-b-0">
        {/* Header strip */}
        <div className="px-4 py-3 border-b border-white/5 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-white">Beam inputs</h2>
            <p className="text-[10px] text-zinc-400">Common values stay visible; optional analysis is disclosed in place.</p>
          </div>
        </div>

        {/* Form body */}
        <div className="flex-1 space-y-2.5 px-3 py-3 lg:max-h-[calc(100vh-13rem)] lg:overflow-y-auto">
          {/* Auto design toggle */}
          <div className="flex items-center justify-between px-3 py-2 rounded-lg bg-white/[0.03] border border-white/8">
            <label className="flex items-center gap-2 text-xs text-white/60">
              <input
                type="checkbox"
                checked={autoDesign}
                onChange={(e) => setAutoDesign(e.target.checked)}
                className="accent-blue-500 w-3.5 h-3.5"
              />
              Auto Design
            </label>
            {state.isDesigning && <Loader2 className="w-3.5 h-3.5 text-blue-400 animate-spin" />}
          </div>

          {inputMode === "catalog" && inputErrors.span ? (
            <div className="text-sm text-rose-300">
              <p role="alert">{inputErrors.span}</p>
              <button type="button" onClick={() => navigate("/workbench/quick/manual")} className="font-semibold underline underline-offset-2">
                Edit span in manual Quick Beam
              </button>
            </div>
          ) : null}
          {inputMode === "catalog" ? (
            <CatalogBeamInputPanel
              values={{
                width: inputs.width,
                depth: inputs.depth,
                effective_depth: inputs.effective_depth,
                clear_cover: inputs.clear_cover ?? 40,
                stirrup_dia_mm: inputs.stirrup_dia_mm ?? 8,
                main_bar_dia_mm: inputs.main_bar_dia_mm ?? 20,
                moment: inputs.moment,
                shear: inputs.shear ?? 0,
                fck: inputs.fck,
                fy: inputs.fy,
              }}
              errors={inputErrors}
              onChange={updateCatalogInput}
              onUseManual={() => navigate("/workbench/quick/manual")}
            />
          ) : (
          <>
          <AccordionSection title="Dimensions">
            <InputField label="Width" value={inputs.width} onChange={(v) => actions.updateInputs({ width: v })} unit="mm" min={150} max={600} error={inputErrors.width} />
            <InputField label="Depth" value={inputs.depth} onChange={(v) => actions.updateInputs({ depth: v })} unit="mm" min={300} max={1200} error={inputErrors.depth} />
            <InputField label="Span" value={spanMeters} onChange={(v) => actions.updateLength(v * 1000)} unit="m" min={1} max={15} step={0.5} error={inputErrors.span} />
            <InputField label="Cover" value={inputs.clear_cover ?? 40} onChange={(v) => actions.updateInputs({ clear_cover: v })} unit="mm" min={20} max={75} error={inputErrors.clear_cover} />
            {inputErrors.effective_depth && <p role="alert" className="col-span-2 text-xs text-rose-300">{inputErrors.effective_depth}</p>}
          </AccordionSection>

          <AccordionSection title="Materials">
            <DropdownField label="Concrete" value={inputs.fck} onChange={(v) => actions.updateInputs({ fck: v })} options={[15, 20, 25, 30, 35, 40]} format={(v) => `M${v}`} />
            <DropdownField label="Steel" value={inputs.fy} onChange={(v) => actions.updateInputs({ fy: v })} options={[415, 500, 550]} format={(v) => `Fe${v}`} />
          </AccordionSection>

          <AccordionSection title="Design Forces">
            <InputField label="Moment (Mu)" value={inputs.moment} onChange={(v) => actions.updateInputs({ moment: v })} unit="kN·m" min={0} max={2000} error={inputErrors.moment} />
            <InputField label="Shear (Vu)" value={inputs.shear ?? 0} onChange={(v) => actions.updateInputs({ shear: v })} unit="kN" min={0} max={1000} error={inputErrors.shear} />

            {/* Load Calculator toggle */}
            <div className="col-span-2 flex items-center gap-2 px-1 pt-1">
              <label className="flex items-center gap-2 text-xs text-white/60 cursor-pointer">
                <input
                  type="checkbox"
                  checked={loadCalcEnabled}
                  onChange={(e) => setLoadCalcEnabled(e.target.checked)}
                  className="accent-cyan-500 w-3.5 h-3.5"
                />
                <Activity className="w-3 h-3 text-cyan-400" />
                Load Calculator
              </label>
            </div>
            {loadCalcEnabled && (
              <>
                <DropdownField label="Support" value={loadCalcSupport} onChange={setLoadCalcSupport as (v: string | number) => void} options={['simply_supported', 'cantilever']} format={(v) => v === 'simply_supported' ? 'SS' : 'Cantilever'} />
                <DropdownField label="Load Type" value={loadCalcType} onChange={setLoadCalcType as (v: string | number) => void} options={['udl', 'point']} format={(v) => v === 'udl' ? 'UDL' : 'Point'} />
                <InputField label={loadCalcType === 'udl' ? 'w' : 'P'} value={loadCalcMagnitude} onChange={setLoadCalcMagnitude} unit={loadCalcType === 'udl' ? 'kN/m' : 'kN'} min={0.1} max={500} step={0.5} />
                {loadCalcType === 'point' && <InputField label="Load position" value={loadCalcPositionMm} onChange={setLoadCalcPositionMm} unit="mm" min={0} max={length} step={100} />}
                <div className="col-span-2 flex gap-2">
                  <button
                    onClick={() => {
                      const load = loadCalcType === 'udl'
                        ? { load_type: 'udl' as const, magnitude: loadCalcMagnitude }
                        : { load_type: 'point' as const, magnitude: loadCalcMagnitude, position_mm: loadCalcPositionMm };
                      const request: LoadAnalysisRequest = {
                        span_mm: length,
                        support_condition: loadCalcSupport,
                        loads: [load],
                        num_points: 51,
                      };
                      const requestNumber = latestLoadRequest.current + 1;
                      latestLoadRequest.current = requestNumber;
                      // Bind a result to the exact inputs submitted. An older network
                      // response must never become transferable after a later request.
                      loadAnalysis.mutate(request, {
                        onSuccess: (result) => {
                          if (latestLoadRequest.current === requestNumber) {
                            setLoadCalculation({ request, result });
                          }
                        },
                      });
                    }}
                    disabled={loadAnalysis.isPending}
                    className="flex-1 py-1.5 rounded-lg bg-cyan-600/20 border border-cyan-500/30 text-[11px] text-cyan-300 hover:bg-cyan-600/30 transition-colors flex items-center justify-center gap-1.5 disabled:opacity-40"
                  >
                    {loadAnalysis.isPending ? <Loader2 className="w-3 h-3 animate-spin" /> : <Activity className="w-3 h-3" />}
                    Compute
                  </button>
                  {loadAnalysisResult && (
                    <button
                      onClick={() => {
                        const d = loadAnalysisResult;
                        const vuAbs = Math.max(Math.abs(d.max_sf_kn), Math.abs(d.min_sf_kn));
                        actions.updateInputs({ moment: d.max_bm_knm, shear: vuAbs });
                      }}
                      disabled={loadAnalysis.isPending || !loadResultMatchesCurrentInputs || cannotTransferLoadResult}
                      title={cannotTransferLoadResult ? "Quick Beam cannot represent hogging moment, tension face, or governing station. Keep the signed diagram and use a checked member workflow." : !loadResultMatchesCurrentInputs ? "Recompute after changing the load calculator inputs." : undefined}
                      className="flex-1 py-1.5 rounded-lg bg-emerald-600/20 border border-emerald-500/30 text-[11px] text-emerald-300 hover:bg-emerald-600/30 transition-colors flex items-center justify-center gap-1.5"
                    >
                      Use Values <ArrowRight className="w-3 h-3" />
                    </button>
                  )}
                </div>
                {loadAnalysis.error && (
                  <p className="col-span-2 text-[10px] text-rose-300" role="alert">
                    Load calculation failed. Check the current inputs and try again.
                  </p>
                )}
                {cannotTransferLoadResult && (
                  <p className="col-span-2 text-[10px] leading-4 text-amber-300/80" role="status">
                    Transfer held. The diagram includes {minimumLoadMoment.toFixed(1)} kN·m of hogging. Quick Beam cannot preserve its tension face or station.
                  </p>
                )}
                {loadAnalysisResult && !loadResultMatchesCurrentInputs && (
                  <p className="col-span-2 text-[10px] leading-4 text-amber-300/80" role="status">
                    Load inputs changed after this diagram was calculated. Recompute before using its values.
                  </p>
                )}
                {loadAnalysisResult && <MiniDiagram data={loadAnalysisResult} />}
              </>
            )}
            <InputField label="Torsion (Tu)" value={inputs.torsion ?? 0} onChange={(v) => actions.updateInputs({ torsion: v })} unit="kN·m" min={0} max={200} step={0.5} error={inputErrors.torsion} />
          </AccordionSection>

          <AccordionSection title="Serviceability" defaultOpen={false}>
            <label className="col-span-2 flex items-center gap-2 text-xs text-white/60 cursor-pointer">
              <input
                type="checkbox"
                checked={inputs.include_serviceability ?? false}
                onChange={(e) => actions.updateInputs({ include_serviceability: e.target.checked })}
                className="accent-blue-500 w-3.5 h-3.5"
              />
              Include maintained Level-A deflection and crack-width checks
            </label>
            {inputs.include_serviceability && (
              <>
                <OptionalInputField label="Check span" value={inputs.span_mm} onChange={(v) => actions.updateInputs({ span_mm: v })} unit="mm" min={1} error={inputErrors.span_mm} />
                <DropdownField label="Check support" value={inputs.support_condition ?? "simply_supported"} onChange={(v) => actions.updateInputs({ support_condition: v })} options={["simply_supported", "continuous", "cantilever"]} format={(v) => v.replaceAll("_", " ")} />
                <DropdownField label="Exposure" value={inputs.crack_width_params?.exposure_class ?? "moderate"} onChange={(v) => updateCrackWidthInput("exposure_class", v)} options={["mild", "moderate", "severe", "very_severe"]} format={(v) => v.replaceAll("_", " ")} />
                <OptionalInputField label="acr" value={inputs.crack_width_params?.acr_mm} onChange={(v) => updateCrackWidthInput("acr_mm", v)} unit="mm" min={0.1} />
                <OptionalInputField label="cmin" value={inputs.crack_width_params?.cmin_mm} onChange={(v) => updateCrackWidthInput("cmin_mm", v)} unit="mm" min={0.1} />
                <OptionalInputField label="h" value={inputs.crack_width_params?.h_mm} onChange={(v) => updateCrackWidthInput("h_mm", v)} unit="mm" min={0.1} />
                <OptionalInputField label="x" value={inputs.crack_width_params?.x_mm} onChange={(v) => updateCrackWidthInput("x_mm", v)} unit="mm" min={0.1} />
                <OptionalInputField label="fs,service" value={inputs.crack_width_params?.fs_service_nmm2} onChange={(v) => updateCrackWidthInput("fs_service_nmm2", v)} unit="N/mm²" min={0} />
                {inputErrors.crack_width_params && <p role="alert" className="col-span-2 text-xs text-rose-300">{inputErrors.crack_width_params}</p>}
                <p className="col-span-2 text-[10px] leading-4 text-zinc-500">Span, crack geometry, and service stress are required explicitly. Empty values are not inferred from the 3D span or reinforcement.</p>
              </>
            )}
          </AccordionSection>
          </>
          )}
        </div>

        {/* Bottom actions */}
        <div className="px-3 pb-3 space-y-2">
          {state.isFallbackActive && (
            <p className="text-center text-[10px] text-zinc-400">{state.transportExplanation}</p>
          )}
          {combinedCase && <p className="text-center text-[10px] text-amber-300/70">BBS, DXF, and PDF are held for combined/serviceability cases; use the identity-bound HTML or JSON report.</p>}
        </div>
      </div>

      {/* Right: 3D Viewport + Results — dynamic layout */}
      <div className="relative flex min-h-[34rem] min-w-0 flex-col bg-zinc-900/30">
        {/* Workflow hint */}
        <div className="px-4 pt-3 pb-2">
          <WorkflowHint
            stepNumber={visibleResult ? 3 : 1}
            totalSteps={4}
            title={visibleResult ? "Review Results" : "Enter Beam Dimensions"}
            description={
              visibleResult
                ? canExport
                  ? "Check the exact governing result and evidence identity before exporting."
                  : "Export and detailing are held until the outer result is PASS."
                : "Fill in dimensions, materials, and forces in the left panel, then click 'Design Beam'."
            }
            nextAction={visibleResult ? (canExport ? (combinedCase ? "Export → HTML/JSON Report" : "Export → BBS/DXF/Report") : "Recalculate or resolve FAIL/HOLD") : "Design Beam"}
            storageKey="workflow_hint_design_view"
          />
        </div>

        {/* Export dropdown (top-right corner, shown when result exists) */}
        {state.result && (
          <div className="absolute top-3 right-3 z-10">
            <button
              onClick={() => canExport && setShowExportMenu(!showExportMenu)}
              disabled={!canExport}
              title={canExport ? "Export current passing design" : "Exports require a current-revision PASS result"}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-zinc-900/80 backdrop-blur border border-white/10 text-xs text-white/60 hover:text-white/90 hover:border-white/20 transition-all disabled:opacity-40 disabled:cursor-not-allowed"
            >
              <Download className="w-3.5 h-3.5" />
              Export
              <ChevronDown className="w-3 h-3" />
            </button>
            {showExportMenu && canExport && (
              <div className="absolute right-0 mt-1.5 w-44 rounded-xl bg-zinc-900 border border-white/10 shadow-2xl shadow-black/50 overflow-hidden">
                {[
                  { label: "Checked BBS (CSV)", blocked: combinedCase, icon: <Download className="w-3.5 h-3.5" />, loading: bbsPending, onClick: () => { exportBBS(exportParams); setShowExportMenu(false); } },
                  { label: "Checked DXF Drawing", blocked: combinedCase, icon: <Ruler className="w-3.5 h-3.5" />, loading: dxfPending, onClick: () => { exportDXF(exportParams); setShowExportMenu(false); } },
                  ...(["html", "json", "pdf"] as const).map((format) => ({
                    label: format === "pdf" ? "Calculation PDF" : `${format.toUpperCase()} Report`,
                    blocked: combinedCase && format === "pdf",
                    icon: <FileText className="w-3.5 h-3.5" />,
                    loading: reportPending,
                    onClick: () => {
                      if (!combinedCase && format !== "pdf") {
                        exportReport({ ...exportParams, format });
                        setShowExportMenu(false);
                        return;
                      }
                      exportReport({
                        width: inputs.width,
                        depth: inputs.depth,
                        fck: inputs.fck,
                        fy: inputs.fy,
                        moment: inputs.moment,
                        shear: inputs.shear ?? 0,
                        torsion: inputs.torsion ?? 0,
                        include_serviceability: inputs.include_serviceability ?? false,
                        ast_required: state.result?.flexure?.ast_required,
                        ast_provided: state.result?.ast_total,
                        utilization: state.result ? governingUtilization(state.result) ?? undefined : undefined,
                        is_safe: state.result?.success,
                        effective_depth: state.result?.effective_depth_used,
                        clear_cover: inputs.clear_cover,
                        stirrup_dia_mm: inputs.stirrup_dia_mm,
                        main_bar_dia_mm: inputs.main_bar_dia_mm,
                        span_mm: inputs.span_mm,
                        support_condition: inputs.support_condition,
                        crack_width_params: inputs.crack_width_params,
                        calculation_identity: trust!.calculationIdentity!,
                        format,
                      });
                      setShowExportMenu(false);
                    },
                  })),
                ].map((item) => (
                  <button key={item.label} onClick={item.onClick} disabled={item.loading || !canExport || item.blocked}
                    title={item.blocked ? "This format cannot represent the checked governing layout." : undefined}
                    className="w-full flex items-center gap-2.5 px-3.5 py-2.5 text-xs text-white/60 hover:bg-white/5 hover:text-white/90 transition-colors disabled:opacity-40">
                    {item.loading ? <div className="w-3.5 h-3.5 rounded-full border border-white/30 border-t-white/70 animate-spin" /> : item.icon}
                    {item.label}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {/* 3D Viewport — expands to fill when no result */}
        <div
          className={`min-h-0 relative transition-all duration-300 ease-in-out ${
            !visibleResult || resultsCollapsed ? "flex-[5]" : "flex-[3]"
          }`}
        >
          <Viewport3D mode="design" forceMode />
          {state.isConnected && state.latency !== null && (
            <div className="absolute top-3 left-3 px-2 py-1 rounded-lg bg-black/50 text-[10px] text-zinc-400 backdrop-blur">
              {state.latency}ms
            </div>
          )}

          {/* Empty state preset button — only when no result and not designing */}
          {!state.result && !state.isDesigning && (
            <div className="absolute bottom-6 left-1/2 -translate-x-1/2">
              <button
                onClick={() => {
                  actions.updateInputs({ width: 300, depth: 500, fck: 25, fy: 500, moment: 120, shear: 75 });
                  actions.updateLength(5000);
                }}
                className="px-4 py-2 rounded-xl bg-blue-600/20 border border-blue-500/30 text-xs text-blue-300 hover:bg-blue-600/30 hover:border-blue-500/50 backdrop-blur transition-all"
              >
                Try: 300×500 · M25 · Mu=120 kN·m →
              </button>
            </div>
          )}
        </div>

        {/* Results — collapses to single bar or expands fully */}
        {visibleResult ? (
          resultsCollapsed ? (
            /* Collapsed: single-line summary bar */
            <div
              className="h-10 shrink-0 border-t border-white/5 flex items-center justify-between px-4 cursor-pointer hover:bg-white/[0.02] transition-colors"
              onClick={() => setResultsCollapsed(false)}
            >
              <CompactResultsBar result={visibleResult} />
              <ChevronUp className="w-3.5 h-3.5 text-zinc-500" />
            </div>
          ) : (
            /* Expanded results panel */
            <div className="flex-[2] min-h-0 border-t border-white/5 flex flex-col">
              <button
                onClick={() => setResultsCollapsed(true)}
                className="h-7 shrink-0 flex items-center justify-end px-3 hover:bg-white/[0.02] transition-colors"
              >
                <ChevronDown className="w-3.5 h-3.5 text-white/20" aria-hidden="true" />
              </button>
              <div className="flex-1 overflow-y-auto px-4 pb-4 space-y-3">
                <CompactResults result={visibleResult} />
                {!combinedCase && <CodeChecksPanel data={codeChecks.data} isPending={codeChecks.isPending} />}
                <RebarSuggestionsPanel data={rebarSuggestions.data} isPending={rebarSuggestions.isPending} />
                {showCompare && !combinedCase ? <ParetoPanel spanMm={length} muKnm={inputs.moment} vuKn={inputs.shear ?? 0} effectiveDepthOffsetMm={comparisonDepthOffsetMm} /> : null}
              </div>
            </div>
          )
        ) : state.error ? (
          <div className="shrink-0 mx-4 mb-4 p-3 rounded-xl bg-red-500/10 border border-red-500/30 flex items-center gap-3">
            <AlertCircle className="w-4 h-4 text-red-400 shrink-0" />
            <div>
              <p className="text-red-400 font-medium text-xs">Design Failed</p>
              <p className="text-[10px] text-red-400/60">{state.error}</p>
            </div>
          </div>
        ) : null}
      </div>
      </div>
      </WorkbenchShell>
    </div>
  );
}

/** Compact results display */
/** Single-line summary bar shown when results panel is collapsed */
function CompactResultsBar({ result }: { result: BeamDesignResponse }) {
  const trust = getTrustPresentation(result);
  const pct = (trust.exactUtilization ?? 0) * 100;
  const isOk = trust.status === "PASS";
  const barColor = trust.exactUtilization === null ? "bg-amber-400" : trust.exactUtilization > 1 ? "bg-rose-500" : trust.exactUtilization > 0.9 ? "bg-amber-400" : "bg-emerald-400";
  return (
    <div className="flex items-center gap-3 flex-1 min-w-0">
      <span className={`text-xs font-semibold ${isOk ? "text-emerald-400" : trust.status === "HOLD" ? "text-amber-400" : "text-rose-400"}`}>
        {isOk ? "✓ PASS" : trust.status === "HOLD" ? "◼ HOLD" : "✕ FAIL"}
      </span>
      <div className="flex items-center gap-1.5 flex-1 min-w-0">
        <div className="w-20 h-1.5 bg-zinc-800 rounded-full overflow-hidden shrink-0">
          <div className={`h-full rounded-full ${barColor}`} style={{ width: `${Math.min(pct, 100)}%` }} />
        </div>
        <span className="text-xs text-zinc-400 tabular-nums">{formatPercent(trust.exactUtilization)}</span>
      </div>
      {result.flexure?.ast_required && (
        <span className="text-xs text-zinc-400 tabular-nums shrink-0">
          Ast {Math.round(result.flexure.ast_required)} mm²
        </span>
      )}
      {result.shear?.stirrup_spacing && (
        <span className="text-xs text-zinc-500 tabular-nums shrink-0">
          Sv {result.shear.stirrup_spacing}
        </span>
      )}
    </div>
  );
}

function CompactResults({ result }: { result: BeamDesignResponse }) {
  const trust = getTrustPresentation(result);
  const isSuccess = trust.status === "PASS";
  return (
    <div className="space-y-3">
      {/* Status */}
      <div className={`p-3 rounded-xl border flex items-center gap-2.5 ${isSuccess ? "bg-green-500/10 border-green-500/30" : trust.status === "HOLD" ? "bg-amber-500/10 border-amber-500/30" : "bg-red-500/10 border-red-500/30"}`}>
        {isSuccess ? <CheckCircle className="w-5 h-5 text-green-400" /> : <AlertCircle className={`w-5 h-5 ${trust.status === "HOLD" ? "text-amber-400" : "text-red-400"}`} />}
        <div>
          <p className={`font-semibold text-sm ${isSuccess ? "text-green-400" : trust.status === "HOLD" ? "text-amber-400" : "text-red-400"}`}>
            {isSuccess ? "Design PASS" : trust.status === "HOLD" ? "Design HOLD" : "Requires Revision"}
          </p>
          <p className="text-[11px] text-white/50">{result.message || "IS 456:2000"}</p>
        </div>
        <div className="ml-auto text-right">
          <p className="text-lg font-bold text-white">{formatPercent(trust.exactUtilization)}</p>
          <p className="text-[10px] text-zinc-400">ratio {formatRatio(trust.exactUtilization)}</p>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-2 text-[10px] text-zinc-400 font-mono">
        <span>Governing: {trust.governingCheck}</span>
        <span>Margin: {formatSignedRatio(trust.margin)}</span>
        <span title={trust.calculationIdentity ?? "Evidence unavailable"}>
          Calc: {trust.calculationIdentity?.slice(0, 12) ?? "unavailable"}
        </span>
      </div>

      {/* Cards row */}
      <div className="grid grid-cols-3 gap-2.5">
        <ResultMiniCard title="Flexure" items={[
          { l: "Ast", v: `${result.flexure?.ast_required?.toFixed(0) || "-"} mm²` },
          { l: "xu", v: `${result.flexure?.xu?.toFixed(1) || "-"} mm` },
          { l: "Mu,cap", v: `${result.flexure?.moment_capacity?.toFixed(0) || "-"} kN·m` },
        ]} />
        <ResultMiniCard title="Shear" items={[
          { l: "τv", v: result.shear?.tau_v ? `${result.shear.tau_v.toFixed(2)} MPa` : "-" },
          { l: "Asv/s", v: result.shear ? `${result.shear.asv_required.toFixed(4)} ${result.shear.asv_required_unit}` : "-" },
          { l: "Sv", v: result.shear?.stirrup_spacing ? `${result.shear.stirrup_spacing} mm` : "-" },
        ]} />
        <ResultMiniCard title="Summary" items={[
          { l: "Ast total", v: `${result.ast_total?.toFixed(0) || "-"} mm²` },
          { l: "Asc", v: `${result.asc_total?.toFixed(0) || "0"} mm²` },
          { l: "Status", v: trust.status },
        ]} />
      </div>

      {result.combined_actions && result.torsion && (
        <div className="grid grid-cols-2 gap-2.5">
          <ResultMiniCard title="Original / Equivalent Actions" items={[
            { l: "Mu / Me", v: `${result.combined_actions.mu_knm.toFixed(1)} / ${result.combined_actions.me_knm.toFixed(1)} kN·m` },
            { l: "Vu / Ve", v: `${result.combined_actions.vu_kn.toFixed(1)} / ${result.combined_actions.ve_kn.toFixed(1)} kN` },
            { l: "Tu", v: `${result.combined_actions.tu_knm.toFixed(1)} kN·m` },
          ]} />
          <ResultMiniCard title={`Torsion · ${result.torsion.source}`} items={[
            { l: "Asv/s total", v: `${result.torsion.asv_total.toFixed(4)} mm²/mm` },
            { l: "Al", v: `${result.torsion.al_torsion.toFixed(1)} mm²` },
            { l: "Closed stirrups", v: result.torsion.requires_closed_stirrups ? "Required" : "Not required" },
          ]} />
          <p className="col-span-2 text-[10px] text-zinc-500">{Object.values(result.torsion.clause_refs).join(" · ")}</p>
        </div>
      )}

      {(result.deflection_check || result.crack_width_check) && (
        <div className="grid grid-cols-2 gap-2.5">
          {result.deflection_check && <ResultMiniCard title="Deflection" items={[
            { l: "Status", v: result.deflection_check.is_ok ? "PASS" : "FAIL" },
            { l: "L/d actual", v: result.deflection_check.span_depth_actual?.toFixed(2) ?? "-" },
            { l: "L/d allowable", v: result.deflection_check.span_depth_allowable?.toFixed(2) ?? "-" },
          ]} />}
          {result.crack_width_check && <ResultMiniCard title="Crack width" items={[
            { l: "Status", v: result.crack_width_check.is_ok ? "PASS" : "FAIL" },
            { l: "Calculated", v: result.crack_width_check.crack_width_mm == null ? "-" : `${result.crack_width_check.crack_width_mm.toFixed(3)} mm` },
            { l: "Limit", v: result.crack_width_check.crack_width_limit_mm == null ? "-" : `${result.crack_width_check.crack_width_limit_mm.toFixed(3)} mm` },
          ]} />}
        </div>
      )}

      {result.holds && result.holds.length > 0 && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-2.5">
          {result.holds.map((hold) => <p key={hold} className="text-xs text-amber-300">• {hold}</p>)}
        </div>
      )}

      {/* Warnings */}
      {result.warnings && result.warnings.length > 0 && (
        <div className="p-2.5 rounded-lg bg-yellow-500/10 border border-yellow-500/30">
          {result.warnings.map((w, i) => (
            <p key={i} className="text-xs text-yellow-400/80">• {w}</p>
          ))}
        </div>
      )}
    </div>
  );
}

function ResultMiniCard({ title, items }: { title: string; items: { l: string; v: string }[] }) {
  return (
    <div className="p-3 rounded-xl bg-white/[0.03] border border-white/8">
      <h4 className="text-[10px] font-semibold text-white/50 uppercase tracking-wider mb-2">{title}</h4>
      <div className="space-y-1.5">
        {items.map((item) => (
          <div key={item.l} className="flex justify-between text-xs">
            <span className="text-zinc-400">{item.l}</span>
            <span className="text-white font-medium">{item.v}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

/* ---------- Code Checks Panel ---------- */

function CodeChecksPanel({ data, isPending }: { data: ReturnType<typeof useCodeChecks>["data"]; isPending: boolean }) {
  const [expanded, setExpanded] = useState(false);
  if (isPending) {
    return (
      <div className="flex items-center gap-2 px-3 py-2 rounded-xl bg-white/[0.02] border border-white/5">
        <Loader2 className="w-3.5 h-3.5 text-blue-400 animate-spin" />
        <span className="text-xs text-zinc-400">Running code checks...</span>
      </div>
    );
  }
  if (!data) return null;

  const passCount = data.checks.filter((c: CheckDetail) => c.passed).length;
  const totalCount = data.checks.length;
  const allPassed = data.passed;

  return (
    <div className={`rounded-xl border ${allPassed ? "bg-green-500/5 border-green-500/20" : "bg-red-500/5 border-red-500/20"}`}>
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center gap-2.5 px-3 py-2.5"
      >
        <Shield className={`w-4 h-4 ${allPassed ? "text-green-400" : "text-red-400"}`} />
        <span className="text-xs font-semibold text-white/80">
          Code Checks: {passCount}/{totalCount} passed
        </span>
        {data.governing_check && (
          <span className="ml-auto text-[10px] text-zinc-400 mr-2">Gov: {data.governing_check}</span>
        )}
        {expanded ? <ChevronDown className="w-3.5 h-3.5 text-zinc-400" /> : <ChevronRight className="w-3.5 h-3.5 text-zinc-400" />}
      </button>
      {expanded && (
        <div className="px-3 pb-3 space-y-1.5">
          {data.checks.map((check: CheckDetail) => (
            <div key={check.name} className="flex items-center gap-2 text-xs">
              {check.passed ? (
                <CheckCircle className="w-3.5 h-3.5 text-green-400 shrink-0" />
              ) : (
                <AlertCircle className="w-3.5 h-3.5 text-red-400 shrink-0" />
              )}
              <span className="text-white/70 flex-1">{check.name}</span>
              <span className="text-[10px] text-zinc-500">{check.clause}</span>
              {check.utilization != null && (
                <span className={`text-[10px] font-medium ${check.utilization <= 1 ? "text-green-400/70" : "text-red-400/70"}`}>
                  {(check.utilization * 100).toFixed(0)}%
                </span>
              )}
            </div>
          ))}
          {data.critical_failures.length > 0 && (
            <div className="mt-2 p-2 rounded-lg bg-red-500/10 border border-red-500/20">
              <p className="text-[10px] font-semibold text-red-400 mb-1">Critical Failures:</p>
              {data.critical_failures.map((f: string, i: number) => (
                <p key={i} className="text-[10px] text-red-400/70">• {f}</p>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/* ---------- Rebar Suggestions Panel ---------- */

function RebarSuggestionsPanel({ data, isPending }: { data: ReturnType<typeof useRebarSuggestions>["data"]; isPending: boolean }) {
  const [expanded, setExpanded] = useState(false);
  if (isPending) {
    return (
      <div className="flex items-center gap-2 px-3 py-2 rounded-xl bg-white/[0.02] border border-white/5">
        <Loader2 className="w-3.5 h-3.5 text-purple-400 animate-spin" />
        <span className="text-xs text-zinc-400">Finding rebar options...</span>
      </div>
    );
  }
  if (!data || data.suggestions.length === 0) return null;

  return (
    <div className="rounded-xl bg-purple-500/5 border border-purple-500/20">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center gap-2.5 px-3 py-2.5"
      >
        <Lightbulb className="w-4 h-4 text-purple-400" />
        <span className="text-xs font-semibold text-white/80">
          {data.suggestion_count} Rebar Option{data.suggestion_count !== 1 ? "s" : ""}
        </span>
        {data.max_savings_percent > 0 && (
          <span className="ml-1 px-1.5 py-0.5 text-[10px] font-medium bg-purple-500/20 text-purple-300 rounded">
            up to {data.max_savings_percent.toFixed(0)}% saving
          </span>
        )}
        {expanded ? <ChevronDown className="w-3.5 h-3.5 text-zinc-400 ml-auto" /> : <ChevronRight className="w-3.5 h-3.5 text-zinc-400 ml-auto" />}
      </button>
      {expanded && (
        <div className="px-3 pb-3 space-y-2">
          {data.suggestions.map((s: SuggestionItem) => (
            <div key={s.id} className="p-2.5 rounded-lg bg-white/[0.03] border border-white/8">
              <div className="flex items-center gap-2 mb-1.5">
                <span className="text-xs font-semibold text-white/90">{s.title}</span>
                <span className={`px-1.5 py-0.5 text-[10px] font-medium rounded ${
                  s.impact === "HIGH" ? "bg-green-500/20 text-green-300" :
                  s.impact === "MEDIUM" ? "bg-yellow-500/20 text-yellow-300" :
                  "bg-white/10 text-white/50"
                }`}>
                  {s.impact}
                </span>
                {s.savings_percent > 0 && (
                  <span className="text-[10px] text-green-400/70 ml-auto">-{s.savings_percent.toFixed(0)}% steel</span>
                )}
              </div>
              <p className="text-[10px] text-white/50 mb-1">{s.description}</p>
              <div className="flex gap-3 text-[10px] text-zinc-400">
                <span>{s.suggested_config.bar_count}Ø{s.suggested_config.bar_dia_mm}mm</span>
                <span>Ast: {s.suggested_config.ast_provided_mm2.toFixed(0)} mm²</span>
                {s.suggested_config.excess_mm2 > 0 && (
                  <span>+{s.suggested_config.excess_mm2.toFixed(0)} mm² excess</span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/* ---------- Input Components ---------- */

function InputField({ label, value, onChange, unit, min, max, step = 1, disabled = false, error }: {
  label: string; value: number; onChange: (v: number) => void; unit: string;
  min?: number; max?: number; step?: number; disabled?: boolean;
  error?: string | null;
}) {
  const fieldId = `design-${label.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
  return (
    <div>
      <label htmlFor={fieldId} className="block text-[10px] text-zinc-400 mb-0.5">
        {label}
      </label>
      <div className="relative">
        <input
          id={fieldId}
          type="number"
          value={Number.isFinite(value) ? value : ""}
          onChange={(e) => onChange(e.target.valueAsNumber)}
          min={min}
          max={max}
          step={step}
          disabled={disabled}
          aria-label={`${label} in ${unit}`}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${fieldId}-error` : undefined}
          className="w-full px-2.5 py-1.5 pr-10 text-xs text-white bg-white/[0.04] border border-white/8 rounded-lg focus:outline-none focus:ring-1 focus:ring-blue-500/50 disabled:opacity-40"
        />
        <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[10px] text-zinc-500" aria-hidden="true">
          {unit}
        </span>
      </div>
      {error ? <p id={`${fieldId}-error`} role="alert" className="mt-1 text-xs text-rose-300">{error}</p> : null}
    </div>
  );
}

function OptionalInputField({ label, value, onChange, unit, min, max, step = 1, error }: {
  label: string; value: number | undefined; onChange: (v: number | undefined) => void;
  unit: string; min?: number; max?: number; step?: number; error?: string;
}) {
  const fieldId = `design-optional-${label.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
  return (
    <div>
      <label htmlFor={fieldId} className="block text-[10px] text-zinc-400 mb-0.5">{label}</label>
      <div className="relative">
        <input
          id={fieldId}
          type="number"
          value={value ?? ""}
          onChange={(event) => onChange(event.target.value === "" ? undefined : Number(event.target.value))}
          min={min}
          max={max}
          step={step}
          aria-label={`${label} in ${unit}`}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${fieldId}-error` : undefined}
          className="w-full px-2.5 py-1.5 pr-12 text-xs text-white bg-white/[0.04] border border-white/8 rounded-lg focus:outline-none focus:ring-1 focus:ring-blue-500/50"
        />
        <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[10px] text-zinc-500" aria-hidden="true">{unit}</span>
      </div>
      {error ? <p id={`${fieldId}-error`} role="alert" className="mt-1 text-xs text-rose-300">{error}</p> : null}
    </div>
  );
}

function DropdownField<T extends string | number>({ label, value, onChange, options, format }: {
  label: string; value: T; onChange: (v: T) => void; options: T[]; format: (v: T) => string;
}) {
  const fieldId = `design-dropdown-${label.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
  return (
    <div>
      <label htmlFor={fieldId} className="block text-[10px] text-zinc-400 mb-0.5">
        {label}
      </label>
      <select
        id={fieldId}
        value={String(value)}
        onChange={(e) => {
          const raw = e.target.value;
          // If options are numbers, parse as number; otherwise keep as string
          const parsed = typeof options[0] === 'number' ? Number(raw) : raw;
          onChange(parsed as T);
        }}
        aria-label={label}
        className="w-full px-2.5 py-1.5 text-xs text-white bg-white/[0.04] border border-white/8 rounded-lg appearance-none cursor-pointer focus:outline-none focus:ring-1 focus:ring-blue-500/50"
      >
        {options.map((opt) => (
          <option key={String(opt)} value={String(opt)} className="bg-zinc-900">{format(opt)}</option>
        ))}
      </select>
    </div>
  );
}

/* ---------- Mini BMD/SFD Diagram ---------- */

function MiniDiagram({ data }: { data: LoadAnalysisResponse }) {
  const w = 260;
  const h = 60;
  const pad = 4;

  const drawPath = (values: number[]) => {
    const maxAbs = Math.max(...values.map(Math.abs), 0.01);
    const n = values.length;
    return values
      .map((v, i) => {
        const x = pad + ((w - 2 * pad) * i) / (n - 1);
        const y = h / 2 - (v / maxAbs) * (h / 2 - pad);
        return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  };

  return (
    <div className="col-span-2 rounded-lg bg-white/[0.03] border border-white/8 p-2 space-y-1">
      <div className="flex justify-between text-[10px] text-zinc-400 px-1">
        <span>Mu,max = <span className="text-cyan-300 font-semibold">{data.max_bm_knm.toFixed(1)}</span> kN·m</span>
        <span>Mu,min = <span className="text-cyan-300 font-semibold">{data.min_bm_knm.toFixed(1)}</span> kN·m</span>
      </div>
      <svg width={w} height={h} className="w-full" viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none">
        {/* Zero line */}
        <line x1={pad} y1={h / 2} x2={w - pad} y2={h / 2} stroke="rgba(255,255,255,0.1)" strokeWidth="1" />
        {/* BMD */}
        <path d={drawPath(data.bmd_knm)} fill="none" stroke="#22d3ee" strokeWidth="1.5" opacity="0.8" />
        {/* SFD */}
        <path d={drawPath(data.sfd_kn)} fill="none" stroke="#a78bfa" strokeWidth="1" opacity="0.5" strokeDasharray="3,2" />
      </svg>
      <div className="flex gap-3 justify-center">
        <span className="text-[9px] text-cyan-400/60 flex items-center gap-1"><span className="w-3 h-0.5 bg-cyan-400 inline-block rounded" /> BMD</span>
        <span className="text-[9px] text-violet-400/60 flex items-center gap-1"><span className="w-3 h-0.5 bg-violet-400 inline-block rounded border-dashed" /> SFD</span>
      </div>
    </div>
  );
}
