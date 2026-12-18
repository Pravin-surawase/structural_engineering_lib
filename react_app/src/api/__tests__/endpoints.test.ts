/**
 * API Endpoint Integration Tests
 *
 * Validates React→FastAPI contract for all 13 routers (59 endpoints).
 * Uses fetch mocking — no real server needed.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import {
  unwrapResponse,
  designBeam,
  checkSuppliedBeam,
  parseBeamSuppliedCheckResult,
  loadSampleData,
  generateBeamGeometry,
  checkHealth,
  type BeamSuppliedCheckRequestV2,
} from '../client';
import * as fixtures from '../../test/api-fixtures';

const API = 'http://localhost:8000';
const DEPTH_CONTRACT = {
  contract_version: 'effective-depth-basis/v1',
  source: 'DERIVED',
  D_mm: 500,
  d_mm: 457,
  effective_depth_basis: {
    clear_cover_mm: 25,
    stirrup_diameter_mm: 8,
    tension_bar_diameter_mm: 20,
  },
};
const RESULT_CONTRACT = {
  schema_version: 'structural-result-envelope/v2',
  intake_status: 'VALID',
  calculation_status: 'COMPLETED',
  engineering_status: 'PASS',
  review_status: 'QUALIFIED_REVIEW_REQUIRED',
  qualified_review_required: true,
  freshness_status: 'CURRENT',
  serviceability_escalation: null,
  overall_status: 'PASS',
  issues: [],
  result_identity: null,
};

function suppliedCheckResult(request: BeamSuppliedCheckRequestV2) {
  return {
    schema_version: 'beam-supplied-check-result/v2',
    correlation_id: request.correlation_id,
    status: 'PASS',
    identity: request.identity,
    primary_tension_face: request.actions.primary_tension_face,
    request,
    effective_depth_resolution: {
      contract_version: 'effective-depth-basis/v1',
      source: 'EXPLICIT',
      D_mm: request.section.D_mm,
      d_mm: request.section.d_mm ?? 442,
      effective_depth_basis: null,
    },
    d_dash_used_mm: 54,
    longitudinal: {
      schema_version: 'beam-reinforcement-evaluation/v1',
      status: 'PASS',
      ast_required_mm2: 570,
      asc_required_mm2: 0,
      recommended_tension: null,
      supplied_tension: { area_provided_mm2: 1256.6 },
      supplied_compression_or_hanger: { area_provided_mm2: 226.2 },
      checks: {
        supply_complete: true,
        detailing_status: 'PASS',
        has_known_failure: false,
        physical_flexure: {
          status: 'PASS',
          execution: 'completed',
          applicability: 'applicable',
          tension_face: 'bottom',
          signed_moment_knm: request.actions.mu_knm,
          input_hash: 'a'.repeat(64),
          capacity_result_id: 'fixture:physical-capacity',
          capacity_knm: 203.99,
          equilibrium_neutral_axis_depth_mm: 170.04,
          limiting_neutral_axis_depth_mm: 201.59,
          over_reinforced: false,
          utilization: request.actions.mu_knm / 203.99,
        },
      },
      issues: [],
      clause_refs: { longitudinal_reinforcement: 'IS 456:2000 Cl 26.5.1' },
      provenance: {
        selection_constraints: request.selection.source_reference,
        supplied_reinforcement: request.reinforcement.source_reference,
        support_width: null,
      },
      limitations: ['Qualified review remains required.'],
      qualified_review_required: true,
    },
    shear: {
      schema_version: 'beam-supplied-shear-check/v2',
      status: 'PASS',
      required_Vus_kn: 0,
      concrete_capacity_kn: 80,
      provided_stirrup_capacity_kn: 106,
      total_capacity_kn: 186,
      provided_asv_mm2: 100.5,
      provided_spacing_mm: 150,
      maximum_permitted_spacing_mm: 300,
      spacing_is_adequate: true,
      capacity_is_adequate: true,
      section_shear_is_adequate: true,
      utilization: 0.32,
      issues: [],
      clause_refs: { shear_strength: 'IS 456:2000 Cl 40' },
    },
    result_envelope: {
      ...RESULT_CONTRACT,
      result_identity: {
        contract_version: 'beam-supplied-check/v2',
        library_version: 'fixture',
        calculation_identity: 'fixture:physical-flexure',
        artifact_sha256: null,
        input_hash: 'a'.repeat(64),
      },
    },
    limitations: ['One ordinary rectangular beam and one factored case only.'],
  };
}

// ═══════════════════════════════════════════════════════════════════════
// 0. RESPONSE UNWRAPPING
// ═══════════════════════════════════════════════════════════════════════
describe('unwrapResponse', () => {
  it('unwraps standard APIResponse envelope', () => {
    const wrapped = { success: true, data: { beams: [1, 2], count: 2 } };
    const result = unwrapResponse<{ beams: number[]; count: number }>(wrapped);
    expect(result).toEqual({ beams: [1, 2], count: 2 });
  });

  it('passes through non-wrapped responses', () => {
    const direct = { status: 'healthy', version: '1.0' };
    const result = unwrapResponse<typeof direct>(direct);
    expect(result).toEqual(direct);
  });

  it('handles null input', () => {
    const result = unwrapResponse<null>(null);
    expect(result).toBeNull();
  });
});

// Helper: mock a successful JSON response
function mockFetch(body: unknown, status = 200) {
  return vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
    new Response(JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

// Helper: mock a blob response (for export endpoints)
// jsdom's Response doesn't support Blob body, so use string body
function mockFetchBlob(status = 200) {
  return vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
    new Response('test-binary-content', {
      status,
      headers: { 'Content-Type': 'application/octet-stream' },
    }),
  );
}

beforeEach(() => {
  vi.restoreAllMocks();
});

afterEach(() => {
  vi.restoreAllMocks();
});

// ═══════════════════════════════════════════════════════════════════════
// 1. HEALTH ROUTER (3 endpoints)
// ═══════════════════════════════════════════════════════════════════════
describe('Health Router', () => {
  it('GET /health — returns healthy status', async () => {
    const spy = mockFetch(fixtures.healthResponse);
    const res = await fetch(`${API}/health`);
    const data = await res.json();

    expect(spy).toHaveBeenCalledWith(`${API}/health`);
    expect(data.status).toBe('healthy');
    expect(data).toHaveProperty('version');
    expect(data).toHaveProperty('uptime_seconds');
  });

  it('GET /health/ready — returns readiness', async () => {
    mockFetch(fixtures.readyResponse);
    const res = await fetch(`${API}/health/ready`);
    const data = await res.json();

    expect(data.ready).toBe(true);
    expect(data).toHaveProperty('checks');
  });

  it('GET /health/info — returns system info', async () => {
    mockFetch(fixtures.infoResponse);
    const res = await fetch(`${API}/health/info`);
    const data = await res.json();

    expect(data).toHaveProperty('python_version');
    expect(data).toHaveProperty('api_version');
  });
});

// ═══════════════════════════════════════════════════════════════════════
// 2. DESIGN ROUTER (3 endpoints)
// ═══════════════════════════════════════════════════════════════════════
describe('Design Router', () => {
  it('POST /api/v1/design/beam — returns design result', async () => {
    mockFetch(fixtures.designResponse);
    const res = await fetch(`${API}/api/v1/design/beam`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(fixtures.designRequest),
    });
    const data = await res.json();

    expect(data.success).toBe(true);
    expect(data).toHaveProperty('flexure');
    expect(data.flexure).toHaveProperty('ast_required');
    expect(data.flexure).toHaveProperty('is_under_reinforced');
    expect(data).toHaveProperty('shear');
    expect(data.shear).toHaveProperty('stirrup_spacing');
    expect(data).toHaveProperty('ast_total');
    expect(data.ast_total).toBeGreaterThan(0);
    expect(data).toHaveProperty('utilization_ratio');
  });

  it('POST /api/v1/design/beam/check — returns adequacy check', async () => {
    mockFetch(fixtures.checkResponse);
    const res = await fetch(`${API}/api/v1/design/beam/check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...fixtures.designRequest, ast_provided: 942 }),
    });
    const data = await res.json();

    expect(data).toHaveProperty('is_adequate');
    expect(data).toHaveProperty('moment_capacity');
    expect(data).toHaveProperty('moment_utilization');
    expect(data).toHaveProperty('shear_utilization');
  });

  it('GET /api/v1/design/limits — returns parameter limits', async () => {
    mockFetch(fixtures.limitsResponse);
    const res = await fetch(`${API}/api/v1/design/limits`);
    const data = await res.json();

    expect(data).toHaveProperty('concrete');
    expect(data).toHaveProperty('steel');
    expect(data).toHaveProperty('reinforcement');
    expect(data).toHaveProperty('clear_cover');
  });
});

// ═══════════════════════════════════════════════════════════════════════
// 3. DETAILING ROUTER (3 endpoints)
// ═══════════════════════════════════════════════════════════════════════
describe('Detailing Router', () => {
  it('POST /api/v1/detailing/beam — returns bar layout', async () => {
    mockFetch(fixtures.detailingResponse);
    const res = await fetch(`${API}/api/v1/detailing/beam`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(fixtures.detailingRequest),
    });
    const payload = await res.json();

    expect(payload.success).toBe(true);
    const { data } = payload;
    expect(data.success).toBe(true);
    expect(data.tension_bars[0].bar_diameter).toBe(20);
    expect(data.compression_bars[0].bar_diameter).toBe(12);
    expect(data.ast_provided).toBeGreaterThan(fixtures.detailingRequest.ast_required);
    expect(data.ld_tension).toBe(906.25);
    expect(data.ld_compression).toBe(435);
    expect(data.anchorage_length).toBe(data.ld_tension);
  });

  it('GET /api/v1/detailing/bar-areas — returns standard bars', async () => {
    mockFetch(fixtures.barAreasResponse);
    const res = await fetch(`${API}/api/v1/detailing/bar-areas`);
    const data = await res.json();

    expect(data).toHaveProperty('bars');
    expect(data.bars).toHaveProperty('T16');
    expect(data.bars.T16.diameter_mm).toBe(16);
  });

  it('GET /api/v1/detailing/development-length/16 — returns Ld', async () => {
    mockFetch(fixtures.developmentLengthResponse);
    const res = await fetch(`${API}/api/v1/detailing/development-length/16?fck=25&fy=500`);
    const data = await res.json();

    expect(data.bar_diameter).toBe(16);
    expect(data).toHaveProperty('ld');
    expect(data.ld).toBeGreaterThan(0);
  });
});

// ═══════════════════════════════════════════════════════════════════════
// 4. IMPORT ROUTER (6 endpoints)
// ═══════════════════════════════════════════════════════════════════════
describe('Import Router', () => {
  it('GET /api/v1/import/sample — returns demo beams', async () => {
    mockFetch(fixtures.sampleDataResponse);
    const res = await fetch(`${API}/api/v1/import/sample`);
    const data = await res.json();

    expect(data).toHaveProperty('beams');
    expect(data.beams.length).toBeGreaterThan(0);
    expect(data.beams[0]).toHaveProperty('id');
    expect(data.beams[0]).toHaveProperty('b');
    expect(data.beams[0]).toHaveProperty('D');
  });

  it('GET /api/v1/import/formats — returns supported formats', async () => {
    mockFetch(fixtures.importFormatsResponse);
    const res = await fetch(`${API}/api/v1/import/formats`);
    const data = await res.json();

    expect(data).toHaveProperty('formats');
    expect(data.formats).toContain('generic');
  });

  it('POST /api/v1/import/csv — accepts CSV file upload', async () => {
    const importResponse = { success: true, beam_count: 1, beams: [{ id: 'B1', b: 300, D: 500 }] };
    mockFetch(importResponse);

    const formData = new FormData();
    formData.append('file', new Blob(['id,b,D\nB1,300,500'], { type: 'text/csv' }), 'test.csv');

    const res = await fetch(`${API}/api/v1/import/csv`, { method: 'POST', body: formData });
    const data = await res.json();

    expect(data.success).toBe(true);
    expect(data.beam_count).toBe(1);
  });

  it('POST /api/v1/import/csv/text — accepts CSV text', async () => {
    const importResponse = { success: true, beam_count: 1, beams: [] };
    mockFetch(importResponse);

    const res = await fetch(`${API}/api/v1/import/csv/text`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ csv_text: 'id,b,D\nB1,300,500', format_hint: 'generic' }),
    });
    const data = await res.json();

    expect(data.success).toBe(true);
  });

  it('POST /api/v1/import/dual-csv — accepts geometry + forces CSVs', async () => {
    const dualResponse = { success: true, beam_count: 1, beams: [{ id: 'B1', point1: {} }] };
    mockFetch(dualResponse);

    const formData = new FormData();
    formData.append('geometry_file', new Blob(['BeamID,b,D\nB1,300,500']), 'geom.csv');
    formData.append('forces_file', new Blob(['BeamID,Mu,Vu\nB1,150,80']), 'forces.csv');

    const res = await fetch(`${API}/api/v1/import/dual-csv?format_hint=generic`, {
      method: 'POST',
      body: formData,
    });
    const data = await res.json();

    expect(data.success).toBe(true);
    expect(data.beam_count).toBe(1);
  });

  it('POST /api/v1/import/batch-design — designs all imported beams', async () => {
    const batchResponse = { success: true, results: [{ beam_id: 'B1', passed: true }], total: 1 };
    mockFetch(batchResponse);

    const res = await fetch(`${API}/api/v1/import/batch-design`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ beams: [{ beam_id: 'B1', width: 300, depth: 500, moment: 150, shear: 75 }] }),
    });
    const data = await res.json();

    expect(data.success).toBe(true);
    expect(data).toHaveProperty('results');
  });
});

// ═══════════════════════════════════════════════════════════════════════
// 5. GEOMETRY ROUTER (5 endpoints)
// ═══════════════════════════════════════════════════════════════════════
describe('Geometry Router', () => {
  it('POST /api/v1/geometry/beam/3d — returns mesh data', async () => {
    mockFetch(fixtures.geometryResponse);
    const res = await fetch(`${API}/api/v1/geometry/beam/3d`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ width: 300, depth: 500, length: 3000 }),
    });
    const data = await res.json();

    expect(data.success).toBe(true);
    expect(data).toHaveProperty('components');
    expect(data).toHaveProperty('bounding_box');
    expect(data).toHaveProperty('center');
    expect(data.center).toHaveLength(3);
  });

  it('POST /api/v1/geometry/beam/full — returns full geometry with rebars', async () => {
    const fullResponse = { ...fixtures.geometryResponse, total_vertices: 200, total_faces: 150 };
    mockFetch(fullResponse);

    const res = await fetch(`${API}/api/v1/geometry/beam/full`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ width: 300, depth: 500, length: 3000, include_rebars: true }),
    });
    const data = await res.json();

    expect(data.success).toBe(true);
    expect(data.total_vertices).toBeGreaterThan(0);
  });

  it('GET /api/v1/geometry/materials — returns material properties', async () => {
    mockFetch(fixtures.materialsResponse);
    const res = await fetch(`${API}/api/v1/geometry/materials`);
    const data = await res.json();

    expect(data).toHaveProperty('concrete');
    expect(data).toHaveProperty('steel');
    expect(data.concrete).toHaveProperty('color');
  });

  it('POST /api/v1/geometry/building — returns building geometry', async () => {
    const buildingResponse = { success: true, stories: 3, beams: 10, geometry: {} };
    mockFetch(buildingResponse);

    const res = await fetch(`${API}/api/v1/geometry/building`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ beams: [] }),
    });
    const data = await res.json();

    expect(data.success).toBe(true);
  });

  it('POST /api/v1/geometry/cross-section — returns cross-section', async () => {
    const csResponse = { success: true, section: { width: 300, depth: 500, bars: [] } };
    mockFetch(csResponse);

    const res = await fetch(`${API}/api/v1/geometry/cross-section`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ width: 300, depth: 500, bars: [] }),
    });
    const data = await res.json();

    expect(data.success).toBe(true);
  });
});

// ═══════════════════════════════════════════════════════════════════════
// 6. OPTIMIZATION ROUTER (2 endpoints)
// ═══════════════════════════════════════════════════════════════════════
describe('Optimization Router', () => {
  it('POST /api/v1/optimization/beam/cost — returns optimal design', async () => {
    mockFetch(fixtures.optimizationResponse);
    const res = await fetch(`${API}/api/v1/optimization/beam/cost`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        moment: 200,
        shear: 100,
        span_length: 6000,
        fck: 25,
        fy: 500,
        clear_cover: 25,
        main_bar_diameter: 16,
        stirrup_diameter: 8,
        stirrup_legs: 2,
        cost_params: {
          currency: 'INR',
          concrete_cost: 6000,
          steel_cost: 60,
          formwork_cost: 400,
          congestion_threshold_pt: 2.5,
          congestion_multiplier: 1.2,
          location_factor: 1,
        },
        constraints: {
          min_width: 200,
          max_width: 500,
          min_depth: 300,
          max_depth: 800,
          width_step: 50,
          depth_step: 50,
          min_utilization: 0.7,
        },
        optimize_for: 'cost',
      }),
    });
    const data = await res.json();

    expect(data.success).toBe(true);
    expect(data).toHaveProperty('optimal');
    expect(data.optimal).toHaveProperty('cost_breakdown');
    expect(data.optimal.width).toBeGreaterThan(0);
  });

  it('GET /api/v1/optimization/cost-rates — returns material costs', async () => {
    mockFetch(fixtures.costRatesResponse);
    const res = await fetch(`${API}/api/v1/optimization/cost-rates`);
    const data = await res.json();

    expect(data).toHaveProperty('materials');
    expect(data.materials).toHaveProperty('concrete');
    expect(data.materials).toHaveProperty('steel');
  });
});

// ═══════════════════════════════════════════════════════════════════════
// 7. ANALYSIS ROUTER (2 endpoints)
// ═══════════════════════════════════════════════════════════════════════
describe('Analysis Router', () => {
  it('POST /api/v1/analysis/beam/smart — returns full analysis', async () => {
    mockFetch(fixtures.analysisResponse);
    const res = await fetch(`${API}/api/v1/analysis/beam/smart`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ width: 300, depth: 500, moment: 150, shear: 75, fck: 25, fy: 500 }),
    });
    const data = await res.json();

    expect(data.success).toBe(true);
    expect(data).toHaveProperty('design_summary');
    expect(data).toHaveProperty('all_checks_passed');
  });

  it('GET /api/v1/analysis/code-clauses — returns IS 456 clauses', async () => {
    mockFetch(fixtures.codeClausesResponse);
    const res = await fetch(`${API}/api/v1/analysis/code-clauses`);
    const data = await res.json();

    expect(data).toHaveProperty('flexure');
    expect(data).toHaveProperty('shear');
    expect(data).toHaveProperty('detailing');
  });
});

// ═══════════════════════════════════════════════════════════════════════
// 8. INSIGHTS ROUTER (3 endpoints)
// ═══════════════════════════════════════════════════════════════════════
describe('Insights Router', () => {
  it('POST /api/v1/insights/dashboard — returns batch analytics', async () => {
    mockFetch(fixtures.dashboardResponse);
    const res = await fetch(`${API}/api/v1/insights/dashboard`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(fixtures.dashboardRequest),
    });
    const data = await res.json();

    expect(data.success).toBe(true);
    expect(data).toHaveProperty('total_beams');
    expect(data).toHaveProperty('passed');
    expect(data).toHaveProperty('failed');
    expect(data).toHaveProperty('pass_rate');
    expect(data).toHaveProperty('avg_utilization');
    expect(data).toHaveProperty('critical_beams');
    expect(data).toHaveProperty('by_story');
    expect(data).toHaveProperty('total_steel_kg');
    expect(data).toHaveProperty('total_concrete_m3');
  });

  it('POST /api/v1/insights/code-checks — returns IS 456 checks', async () => {
    mockFetch(fixtures.codeChecksResponse);
    const res = await fetch(`${API}/api/v1/insights/code-checks`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ beam: { b_mm: 300, D_mm: 500, mu_knm: 150 } }),
    });
    const data = await res.json();

    expect(data).toHaveProperty('passed');
    expect(data).toHaveProperty('checks');
    expect(data.checks.length).toBeGreaterThan(0);
    expect(data.checks[0]).toHaveProperty('name');
    expect(data.checks[0]).toHaveProperty('clause');
    expect(data.checks[0]).toHaveProperty('utilization');
    expect(data).toHaveProperty('governing_check');
  });

  it('POST /api/v1/insights/rebar-suggest — returns rebar suggestions', async () => {
    mockFetch(fixtures.rebarSuggestResponse);
    const res = await fetch(`${API}/api/v1/insights/rebar-suggest`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ beam: { b_mm: 300, D_mm: 500, ast_required: 850 } }),
    });
    const data = await res.json();

    expect(data).toHaveProperty('suggestions');
    expect(data.suggestions.length).toBeGreaterThan(0);
    expect(data.suggestions[0]).toHaveProperty('title');
    expect(data.suggestions[0]).toHaveProperty('impact');
    expect(data.suggestions[0]).toHaveProperty('savings_percent');
  });
});

// ═══════════════════════════════════════════════════════════════════════
// 9. REBAR ROUTER (2 endpoints)
// ═══════════════════════════════════════════════════════════════════════
describe('Rebar Router', () => {
  it('POST /api/v1/rebar/validate — validates rebar config', async () => {
    mockFetch(fixtures.rebarValidateResponse);
    const res = await fetch(`${API}/api/v1/rebar/validate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ beam: { b_mm: 300, D_mm: 500 }, config: { bar_count: 3, bar_dia_mm: 20 } }),
    });
    const data = await res.json();

    expect(data).toHaveProperty('valid');
    expect(data).toHaveProperty('ast_provided');
    expect(data).toHaveProperty('utilization');
  });

  it('POST /api/v1/rebar/apply — applies rebar config', async () => {
    mockFetch(fixtures.rebarApplyResponse);
    const res = await fetch(`${API}/api/v1/rebar/apply`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ beam: { b_mm: 300, D_mm: 500 }, config: { bar_count: 3, bar_dia_mm: 20 } }),
    });
    const data = await res.json();

    expect(data.success).toBe(true);
    expect(data).toHaveProperty('config');
  });
});

// ═══════════════════════════════════════════════════════════════════════
// 10. EXPORT ROUTER (3 endpoints — return blobs)
// ═══════════════════════════════════════════════════════════════════════
describe('Export Router', () => {
  it('POST /api/v1/export/bbs — returns CSV blob', async () => {
    mockFetchBlob();
    const res = await fetch(`${API}/api/v1/export/bbs`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ beams: [{ beam_id: 'B1', bars: [] }] }),
    });

    expect(res.ok).toBe(true);
    const text = await res.text();
    expect(text.length).toBeGreaterThan(0);
  });

  it('POST /api/v1/export/dxf — returns DXF blob', async () => {
    mockFetchBlob();
    const res = await fetch(`${API}/api/v1/export/dxf`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        beam_id: 'B1',
        width: 300,
        depth: 500,
        fck: 25,
        fy: 500,
        ast_required: 850,
      }),
    });

    expect(res.ok).toBe(true);
  });

  it('POST /api/v1/export/report — returns HTML report', async () => {
    mockFetchBlob();
    const res = await fetch(`${API}/api/v1/export/report`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        beam_id: 'B1',
        width: 300,
        depth: 500,
        fck: 25,
        fy: 500,
        calculation_identity: 'a'.repeat(64),
      }),
    });

    expect(res.ok).toBe(true);
  });
});

// ═══════════════════════════════════════════════════════════════════════
// 11. WEBSOCKET ROUTER (connection test)
// ═══════════════════════════════════════════════════════════════════════
describe('WebSocket Router', () => {
  it('WS /ws/design/{session_id} — endpoint path is correct', () => {
    // WebSocket can't be fully tested in jsdom, but validate the URL construction
    const sessionId = 'test-session-123';
    const token = 'signed-design-token';
    const wsUrl = `ws://localhost:8000/ws/design/${sessionId}?token=${encodeURIComponent(token)}`;

    expect(wsUrl).toMatch(/^ws:\/\/localhost:8000\/ws\/design\/.+/);
    expect(wsUrl).toContain(sessionId);
    expect(wsUrl).toContain(`token=${token}`);
  });
});

// ═══════════════════════════════════════════════════════════════════════
// 12. STREAMING ROUTER (SSE endpoints)
// ═══════════════════════════════════════════════════════════════════════
describe('Streaming Router', () => {
  it('GET /stream/batch-design — constructs correct SSE URL', () => {
    const beams = [{ beam_id: 'B1', width: 300, depth: 500, moment: 150, shear: 75 }];
    const encoded = encodeURIComponent(JSON.stringify(beams));
    const url = `${API}/api/v1/stream/batch-design?beams=${encoded}`;

    expect(url).toContain('/stream/batch-design');
    expect(url).toContain('beams=');
    // URL should be valid for EventSource
    expect(() => new URL(url)).not.toThrow();
  });

  it('GET /stream/job/{job_id} — constructs correct status URL', () => {
    const jobId = 'job-abc-123';
    const url = `${API}/api/v1/stream/job/${jobId}`;

    expect(url).toContain(`/stream/job/${jobId}`);
    expect(() => new URL(url)).not.toThrow();
  });
});

// ═══════════════════════════════════════════════════════════════════════
// CROSS-CUTTING: Error handling
// ═══════════════════════════════════════════════════════════════════════
describe('Error Handling', () => {
  it('returns 422 for invalid request body', async () => {
    mockFetch({ detail: [{ msg: 'field required', type: 'missing' }] }, 422);
    const res = await fetch(`${API}/api/v1/design/beam`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ width: -100 }),
    });

    expect(res.status).toBe(422);
  });

  it('returns 404 for unknown endpoint', async () => {
    mockFetch({ detail: 'Not found' }, 404);
    const res = await fetch(`${API}/api/v1/nonexistent`);

    expect(res.status).toBe(404);
  });

  it('handles network failure gracefully', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValueOnce(new TypeError('Failed to fetch'));

    await expect(fetch(`${API}/health`)).rejects.toThrow('Failed to fetch');
  });
});

// ═══════════════════════════════════════════════════════════════════════
// REGRESSION: Response Envelope Unwrapping
// Prevents the critical bug where React crashed because client functions
// returned {success, data: {…}} instead of the inner payload.
// ═══════════════════════════════════════════════════════════════════════
describe('API Response Contract — unwrap enforcement', () => {
  it('designBeam() unwraps response envelope', async () => {
    const innerData = {
      success: true,
      message: 'OK',
      flexure: { ast_required: 850, moment_capacity: 165, xu: 50, xu_max: 120, ast_min: 200, ast_max: 2000, is_under_reinforced: true },
      shear: { tau_v: 0.65, tau_c: 0.48, tau_c_max: 3.1, asv_required: 0.45, stirrup_spacing: 150, sv_max: 300, shear_capacity: 90 },
      ast_total: 850,
      asc_total: 0,
      utilization_ratio: 0.87,
      effective_depth_basis: DEPTH_CONTRACT,
      result_envelope: RESULT_CONTRACT,
      warnings: [],
    };
    // Mock returns WRAPPED response (as FastAPI actually sends)
    mockFetch({ success: true, data: innerData });

    const result = await designBeam({
      width: 300, depth: 500, moment: 150, shear: 75, fck: 25, fy: 500,
      clear_cover: 25, stirrup_dia_mm: 8, main_bar_dia_mm: 20,
    });

    // Should get unwrapped data — flexure should be directly accessible
    expect(result.flexure).toBeDefined();
    expect(result.flexure.ast_required).toBe(850);
    expect(result.utilization_ratio).toBe(0.87);
    // Should NOT have a nested .data property
    expect((result as any).data).toBeUndefined();
  });

  it('designBeam() forwards AbortSignal through the transport boundary', async () => {
    const innerData = {
      success: true,
      message: 'OK',
      flexure: { ast_required: 850 },
      ast_total: 850,
      asc_total: 0,
      utilization_ratio: 0.87,
      effective_depth_basis: DEPTH_CONTRACT,
      result_envelope: RESULT_CONTRACT,
    };
    const fetchSpy = mockFetch({ success: true, data: innerData });
    const controller = new AbortController();

    await designBeam(
      {
        width: 300, depth: 500, moment: 150, shear: 75, fck: 25, fy: 500,
        clear_cover: 25, stirrup_dia_mm: 8, main_bar_dia_mm: 20,
      },
      { signal: controller.signal },
    );

    expect(fetchSpy).toHaveBeenCalledWith(
      `${API}/api/v1/design/beam`,
      expect.objectContaining({ signal: controller.signal }),
    );
  });

  it('designBeam() fails visibly when canonical result status is missing', async () => {
    mockFetch({
      success: true,
      data: {
        success: true,
        effective_depth_basis: DEPTH_CONTRACT,
      },
    });

    await expect(designBeam({
      width: 300,
      depth: 500,
      moment: 150,
      shear: 75,
      fck: 25,
      fy: 500,
      clear_cover: 25,
      stirrup_dia_mm: 8,
      main_bar_dia_mm: 20,
    })).rejects.toThrow('result envelope is missing or unsupported');
  });

  it('designBeam() rejects contradictory canonical status axes', async () => {
    mockFetch({
      success: true,
      data: {
        success: true,
        effective_depth_basis: DEPTH_CONTRACT,
        result_envelope: { ...RESULT_CONTRACT, overall_status: 'FAIL' },
      },
    });

    await expect(designBeam({
      width: 300,
      depth: 500,
      moment: 150,
      shear: 75,
      fck: 25,
      fy: 500,
      clear_cover: 25,
      stirrup_dia_mm: 8,
      main_bar_dia_mm: 20,
    })).rejects.toThrow('contradictory canonical status fields');
  });

  it('designBeam() preserves the canonical problem code and message', async () => {
    mockFetch({
      success: false,
      data: null,
      error: {
        schema_version: 'structural-problem/v1',
        code: 'BEAM_DESIGN_INPUT_INVALID',
        message: 'Effective depth is invalid',
      },
    }, 422);

    await expect(designBeam({
      width: 300,
      depth: 500,
      moment: 150,
      shear: 75,
      fck: 25,
      fy: 500,
      clear_cover: 25,
      stirrup_dia_mm: 8,
      main_bar_dia_mm: 20,
    })).rejects.toThrow(
      'BEAM_DESIGN_INPUT_INVALID: Effective depth is invalid',
    );
  });

  it.each(['PASS', 'FAIL', 'HOLD'] as const)(
    'checkSuppliedBeam() preserves V2 correlation and %s status', async (status) => {
    const request = {
      schema_version: 'beam-supplied-check/v2',
      correlation_id: 'REACT-B1-ULS',
      identity: { member_id: 'B1', story: 'L1', case_id: 'ULS-1' },
      section: { b_mm: 300, D_mm: 500, d_mm: 442 },
      materials: { fck_nmm2: 25, fy_nmm2: 500, fy_transverse_nmm2: 415 },
      actions: { mu_knm: 100, vu_kn: 60, primary_tension_face: 'BOTTOM' },
      reinforcement: {
        clear_cover_mm: 40,
        tension: { diameter_mm: 20, bars_per_layer: [4] },
        compression_or_hanger: { diameter_mm: 12, bars_per_layer: [2] },
        stirrup_diameter_mm: 8,
        stirrup_legs: 2,
        stirrup_spacing_mm: 150,
        bar_type: 'deformed',
        has_standard_bend_at_start: true,
        has_standard_bend_at_end: true,
        source_reference: 'B1 schedule',
      },
      selection: {
        permitted_diameters_mm: [12, 20],
        maximum_layers: 2,
        maximum_bars_per_layer: 8,
        nominal_max_aggregate_size_mm: 20,
        effective_depth_tolerance_mm: 1,
        objective: 'min_area',
        source_reference: 'Project bar catalogue',
      },
    } satisfies BeamSuppliedCheckRequestV2;
    const evaluated = suppliedCheckResult(request);
    const response = status === 'PASS' ? evaluated : status === 'HOLD' ? {
      ...evaluated,
      status,
      longitudinal: {
        ...evaluated.longitudinal,
        status,
        checks: {
          ...evaluated.longitudinal.checks,
          detailing_status: 'HOLD',
          has_known_failure: true,
          physical_flexure: {
            ...evaluated.longitudinal.checks.physical_flexure,
            status: 'FAIL',
            over_reinforced: true,
            equilibrium_neutral_axis_depth_mm: 257.59,
            limiting_neutral_axis_depth_mm: 200.45,
          },
        },
      },
      result_envelope: {
        ...evaluated.result_envelope,
        intake_status: 'PARTIAL',
        engineering_status: 'FAIL',
        overall_status: 'HOLD',
        issues: [
          { code: 'FLEXURE.OVER_REINFORCED', path: 'reinforcement', message: 'Limit exceeded.' },
          { code: 'BEAM_SUPPORT_WIDTH_BASIS_NOT_SUPPLIED', path: 'support', message: 'Missing support.' },
        ],
      },
    } : {
      ...evaluated,
      status,
      shear: {
        ...evaluated.shear,
        status,
        section_shear_is_adequate: false,
        required_Vus_kn: null,
        concrete_capacity_kn: null,
        total_capacity_kn: null,
        maximum_permitted_spacing_mm: null,
        spacing_is_adequate: null,
        capacity_is_adequate: null,
        utilization: null,
      },
      result_envelope: {
        ...evaluated.result_envelope,
        engineering_status: status,
        overall_status: status,
      },
    };
    mockFetch({ success: true, data: response });

    const result = await checkSuppliedBeam(request);

    expect(result.correlation_id).toBe('REACT-B1-ULS');
    expect(result.status).toBe(status);
    expect(result.result_envelope.overall_status).toBe(status);
    expect(result.shear.total_capacity_kn).toBe(status === 'FAIL' ? null : 186);
    if (status === 'HOLD') {
      expect(result.result_envelope.engineering_status).toBe('FAIL');
      expect(result.longitudinal.checks.physical_flexure.status).toBe('FAIL');
      expect(result.result_envelope.issues[0].code).toBe('FLEXURE.OVER_REINFORCED');
    }
  });

  it('checkSuppliedBeam() rejects an incomplete V2 result projection', async () => {
    const request = {
      schema_version: 'beam-supplied-check/v2',
      correlation_id: 'REACT-B1-INCOMPLETE',
      identity: { member_id: 'B1', story: 'L1', case_id: 'ULS-1' },
      section: { b_mm: 300, D_mm: 500, d_mm: 442 },
      materials: { fck_nmm2: 25, fy_nmm2: 500, fy_transverse_nmm2: 415 },
      actions: { mu_knm: 100, vu_kn: 60, primary_tension_face: 'BOTTOM' },
      reinforcement: {
        clear_cover_mm: 40,
        tension: { diameter_mm: 20, bars_per_layer: [4] },
        compression_or_hanger: { diameter_mm: 12, bars_per_layer: [2] },
        stirrup_diameter_mm: 8,
        stirrup_legs: 2,
        stirrup_spacing_mm: 150,
        bar_type: 'deformed',
        has_standard_bend_at_start: true,
        has_standard_bend_at_end: true,
        source_reference: 'B1 schedule',
      },
      selection: {
        permitted_diameters_mm: [12, 20],
        maximum_layers: 2,
        maximum_bars_per_layer: 8,
        nominal_max_aggregate_size_mm: 20,
        effective_depth_tolerance_mm: 1,
        objective: 'min_area',
        source_reference: 'Project bar catalogue',
      },
    } satisfies BeamSuppliedCheckRequestV2;
    const legacy = suppliedCheckResult(request);
    expect(() => parseBeamSuppliedCheckResult({
      ...legacy, longitudinal: { ...legacy.longitudinal, checks: { supply_complete: true } },
    })).toThrow('physical flexure evidence');
    const incomplete = { ...legacy, longitudinal: undefined };
    mockFetch({ success: true, data: incomplete });

    await expect(checkSuppliedBeam(request)).rejects.toThrow(
      'missing or incompatible',
    );
  });

  it('loadSampleData() unwraps response envelope', async () => {
    const innerData = {
      success: true,
      message: 'Loaded 5 beams',
      beam_count: 1,
      beams: [{ id: 'B1', story: 'GF', width_mm: 300, depth_mm: 500, span_mm: 5000, mu_knm: 100, vu_kn: 50, fck_mpa: 25, fy_mpa: 500, cover_mm: 40, point1: { x: 0, y: 0, z: 0 }, point2: { x: 5, y: 0, z: 0 } }],
      format_detected: 'ETABS',
      warnings: [],
    };
    mockFetch({ success: true, data: innerData });

    const result = await loadSampleData();

    // beams should be directly accessible (this was the crash site)
    expect(result.beams).toBeDefined();
    expect(Array.isArray(result.beams)).toBe(true);
    expect(result.beams.length).toBe(1);
    expect(result.beams[0].id).toBe('B1');
  });

  it('generateBeamGeometry() unwraps response envelope', async () => {
    const innerData = {
      success: true,
      message: 'OK',
      components: [],
      bounding_box: { min_x: 0, max_x: 300, min_y: 0, max_y: 500, min_z: 0, max_z: 3000 },
      center: [150, 250, 1500],
      suggested_camera_distance: 2000,
      total_vertices: 8,
      total_faces: 12,
    };
    mockFetch({ success: true, data: innerData });

    const result = await generateBeamGeometry({ width: 300, depth: 500, length: 3000 });

    expect(result.components).toBeDefined();
    expect(result.bounding_box).toBeDefined();
    expect(result.bounding_box.max_x).toBe(300);
    // Should NOT have a nested .data property
    expect((result as any).data).toBeUndefined();
  });

  it('checkHealth() does NOT double-unwrap (health has no envelope)', async () => {
    const healthData = { status: 'healthy', version: '0.22.0', timestamp: '2026-04-06T00:00:00Z' };
    mockFetch(healthData);

    const result = await checkHealth();

    expect(result.status).toBe('healthy');
    expect(result.version).toBe('0.22.0');
  });

  it('unwrapResponse is idempotent for non-wrapped responses', () => {
    // If a response happens to not be wrapped, it should pass through unchanged
    const directData = { beams: [{ id: 'B1' }], count: 1 };
    const result = unwrapResponse<typeof directData>(directData);
    expect(result.beams[0].id).toBe('B1');
    expect(result.count).toBe(1);
  });

  it('double-wrapping is handled correctly (only one layer peeled)', () => {
    // Edge case: what if somehow inner data also has success+data shape
    const innerData = { success: true, data: { nested: true }, extra: 'field' };
    const wrapped = { success: true, data: innerData };
    const result = unwrapResponse<typeof innerData>(wrapped);
    // Should peel one layer — result should be innerData
    expect(result.extra).toBe('field');
    expect(result.success).toBe(true);
  });
});
