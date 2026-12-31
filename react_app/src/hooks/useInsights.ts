/**
 * useInsights Hook
 *
 * Provides hooks for dashboard aggregation, live code checks,
 * and rebar optimization suggestions.
 *
 * Uses the /api/v1/insights/* endpoints which wrap the
 * structural_lib.dashboard module.
 */
import { useMutation } from "@tanstack/react-query";
import { unwrapResponse } from '../api/client';

import { API_BASE_URL } from '../config';

// =============================================================================
// Types
// =============================================================================

export interface BeamResult {
  beam_id: string;
  story: string;
  is_valid: boolean;
  utilization: number | null;
  ast_provided: number;
  strength_status?: 'PASS' | 'FAIL' | 'HOLD';
  layout_status?: 'PASS' | 'FAIL' | 'HOLD';
  checked_steel_weight_kg?: number;
  b_mm: number;
  D_mm: number;
  span_mm: number;
  warnings: string[];
}

export interface StoryStats {
  total: number;
  passed: number;
  failed: number;
  held: number;
}

export interface DashboardData {
  success: boolean;
  message: string;
  total_beams: number;
  passed: number;
  failed: number;
  held: number;
  strength_passed: number;
  strength_failed: number;
  pass_rate: number;
  warnings_count: number;
  avg_utilization: number | null;
  max_utilization: number | null;
  min_utilization: number | null;
  total_steel_kg: number;
  total_concrete_m3: number;
  critical_beams: string[];
  by_story: Record<string, StoryStats>;
}

export interface CheckDetail {
  name: string;
  clause: string;
  passed: boolean;
  value: number;
  limit: number;
  utilization?: number;
}

export interface CodeChecksResult {
  success: boolean;
  message: string;
  passed: boolean;
  checks: CheckDetail[];
  critical_failures: string[];
  warnings: string[];
  utilization: number | null;
  governing_check: string;
}

export interface SuggestionItem {
  id: string;
  title: string;
  description: string;
  impact: "LOW" | "MEDIUM" | "HIGH";
  savings_percent: number;
  suggested_config: {
    bar_count: number;
    bar_dia_mm: number;
    ast_provided_mm2: number;
    excess_mm2: number;
  };
  rationale: string;
}

export interface RebarSuggestionsResult {
  success: boolean;
  message: string;
  beam_id: string;
  suggestion_count: number;
  suggestions: SuggestionItem[];
  current_ast_mm2: number;
  min_ast_mm2: number;
  max_savings_percent: number;
}

// =============================================================================
// Dashboard Hook
// =============================================================================

interface DashboardRequest {
  results: BeamResult[];
}

async function fetchDashboard(
  request: DashboardRequest
): Promise<DashboardData> {
  const response = await fetch(`${API_BASE_URL}/api/v1/insights/dashboard`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || "Dashboard generation failed");
  }

  return response.json().then(unwrapResponse<DashboardData>);
}

/**
 * Hook for generating dashboard summaries from beam results.
 *
 * @example
 * const { mutate, data, isPending } = useDashboardInsights();
 * mutate({ results: designedBeams });
 */
export function useDashboardInsights() {
  return useMutation({
    mutationFn: fetchDashboard,
    mutationKey: ["dashboard"],
  });
}

// =============================================================================
// Code Checks Hook
// =============================================================================

interface BeamParams {
  b_mm?: number;
  D_mm?: number;
  d_mm?: number;
  span_mm?: number;
  fck_mpa?: number;
  fy_mpa?: number;
  mu_knm?: number;
  vu_kn?: number;
}

interface RebarParams {
  ast_mm2?: number;
  bar_count?: number;
  bar_dia_mm?: number;
}

interface CodeChecksRequest {
  beam: BeamParams;
  config?: RebarParams | null;
}

async function fetchCodeChecks(
  request: CodeChecksRequest
): Promise<CodeChecksResult> {
  const response = await fetch(`${API_BASE_URL}/api/v1/insights/code-checks`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || "Code checks failed");
  }

  return response.json().then(unwrapResponse<CodeChecksResult>);
}

/**
 * Hook for live IS 456 code checks during editing.
 *
 * @example
 * const { mutate, data, isPending } = useCodeChecks();
 * mutate({ beam: beamData, config: rebarConfig });
 */
export function useCodeChecks() {
  return useMutation({
    mutationFn: fetchCodeChecks,
    mutationKey: ["code-checks"],
  });
}

// =============================================================================
// Rebar Suggestions Hook
// =============================================================================

interface RebarSuggestRequest {
  beam_id?: string;
  ast_required: number;
  ast_provided?: number;
  bar_count?: number;
  bar_dia_mm?: number;
  b_mm?: number;
  cover_mm?: number;
}

async function fetchRebarSuggestions(
  request: RebarSuggestRequest
): Promise<RebarSuggestionsResult> {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/insights/rebar-suggest`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    }
  );

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || "Rebar suggestion failed");
  }

  return response.json().then(unwrapResponse<RebarSuggestionsResult>);
}

/**
 * Hook for rebar optimization suggestions.
 *
 * @example
 * const { mutate, data, isPending } = useRebarSuggestions();
 * mutate({ ast_required: 500, b_mm: 300 });
 */
export function useRebarSuggestions() {
  return useMutation({
    mutationFn: fetchRebarSuggestions,
    mutationKey: ["rebar-suggestions"],
  });
}

// =============================================================================
// Project BOQ Hook
// =============================================================================

export interface ProjectBOQSteelEntry {
  grade: string;
  total_weight_kg: number;
  cost_inr: number;
}

export interface ProjectBOQConcreteEntry {
  grade: string;
  total_volume_m3: number;
  cost_inr: number;
}

export interface ProjectBOQStoryEntry {
  story: string;
  beam_count: number;
  steel_kg: number;
  concrete_m3: number;
  cost_inr: number;
}

export interface ProjectBOQResponse {
  success: boolean;
  project_name: string;
  total_beams: number;
  steel: ProjectBOQSteelEntry[];
  concrete: ProjectBOQConcreteEntry[];
  by_story: ProjectBOQStoryEntry[];
  grand_total_steel_kg: number;
  grand_total_concrete_m3: number;
  grand_total_cost_inr: number;
  evidence: ProjectBOQEvidence;
}

export interface ProjectBOQEvidence {
  artifact_schema: string;
  artifact_schema_version: string;
  library_version: string;
  calculation_identity: string;
  normalized_input_hash: string;
  dataset_id: string | null;
  dataset_version: string | null;
  dataset_sha256: string | null;
  unit_system: string;
  explicit_units: Record<string, string>;
  generated_at: string;
  qualified_review_required: boolean;
  qualified_review_requirement: string;
}

interface ProjectBOQBeam {
  beam_id: string;
  story: string;
  b_mm: number;
  D_mm: number;
  span_mm: number;
  fck: number;
  steel_weight_kg: number;
}

interface ProjectBOQRequest {
  project_name?: string;
  beams: ProjectBOQBeam[];
  dataset?: {
    dataset_id: string;
    dataset_version: string;
    dataset_sha256: string;
  };
}

async function fetchProjectBOQ(
  request: ProjectBOQRequest
): Promise<ProjectBOQResponse> {
  const response = await fetch(`${API_BASE_URL}/api/v1/insights/project-boq`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || "Project BOQ generation failed");
  }

  return response.json().then(unwrapResponse<ProjectBOQResponse>);
}

/**
 * Hook for generating project-level Bill of Quantities.
 *
 * @example
 * const { mutate, data, isPending } = useProjectBOQ();
 * mutate({ beams: mappedBeams });
 */
export function useProjectBOQ() {
  return useMutation({
    mutationFn: fetchProjectBOQ,
    mutationKey: ["project-boq"],
  });
}
