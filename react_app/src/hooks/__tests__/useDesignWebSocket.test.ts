import { describe, expect, it } from 'vitest';

import {
  buildDesignWebSocketUrl,
  normalizeWebSocketDesignResult,
  requiresCanonicalHttp,
} from '../useDesignWebSocket';

describe('buildDesignWebSocketUrl', () => {
  it('requires and safely encodes the design JWT', () => {
    expect(buildDesignWebSocketUrl('ws://localhost:8000', 'session-1', 'a+b/c=')).toBe(
      'ws://localhost:8000/ws/design/session-1?token=a%2Bb%2Fc%3D',
    );
    expect(() => buildDesignWebSocketUrl('ws://localhost:8000', 'session-1', '')).toThrow(
      'design scope',
    );
  });
});

describe('normalizeWebSocketDesignResult', () => {
  it('preserves the complete design response contract', () => {
    const result = normalizeWebSocketDesignResult({
      success: true,
      message: 'Design complete',
      flexure: {
        ast_required: 1036,
        ast_min: 222,
        ast_max: 5400,
        xu: 167,
        xu_max: 192,
        is_under_reinforced: true,
        moment_capacity: 162,
        asc_required: 0,
      },
      shear: {
        tau_v: 0.66,
        tau_c: 0.48,
        tau_c_max: 3.1,
        asv_required: 0.22,
        stirrup_spacing: 300,
        sv_max: 300,
        shear_capacity: 92,
      },
      ast_total: 1036,
      asc_total: 0,
      utilization_ratio: 0.926,
      effective_depth_used: 402,
      warnings: [],
    });

    expect(result.success).toBe(true);
    expect(result.utilization_ratio).toBe(0.926);
    expect(result.flexure.moment_capacity).toBe(162);
    expect(result.effective_depth_used).toBe(402);
    expect(result.shear?.tau_c_max).toBe(3.1);
    expect(result.shear?.shear_capacity).toBe(92);
    expect(result.shear?.asv_required_unit).toBe('mm²/mm');
    expect(result.holds).toContain('WEBSOCKET_EVIDENCE_IDENTITY_MISSING');
    expect(result.result_envelope.engineering_status).toBe('HOLD');
    expect(result.result_envelope.issues[0].code).toBe(
      'WEBSOCKET_CANONICAL_ENVELOPE_MISSING',
    );
  });

  it('continues to read legacy WebSocket field names', () => {
    const result = normalizeWebSocketDesignResult({
      flexure: { ast_required: 900, mu_lim: 140, is_safe: true },
      shear: { tv: 0.7, tc: 0.5, spacing: 250 },
    });

    expect(result.success).toBe(true);
    expect(result.flexure.moment_capacity).toBe(140);
    expect(result.shear?.tau_v).toBe(0.7);
    expect(result.shear?.stirrup_spacing).toBe(250);
    expect(result.shear?.shear_capacity).toBeNull();
  });

  it('requires canonical HTTP for torsion or serviceability inputs', () => {
    expect(requiresCanonicalHttp({ torsion: 10 })).toBe(true);
    expect(requiresCanonicalHttp({ include_serviceability: true })).toBe(true);
    expect(requiresCanonicalHttp({ torsion: 0, include_serviceability: false })).toBe(false);
  });
});

it('retains an authoritative unavailable utilization and its reason', () => {
  const unavailable = { governing_utilization: { code: 'UTILIZATION_NOT_EVALUATED' as const, reason: 'Capacity cannot be evaluated' } };
  const normalized = normalizeWebSocketDesignResult({
    flexure: { ast_required: 900, mu_lim: 140, is_safe: false },
    utilization_ratio: 2,
    governing_utilization: null,
    unavailable_utilizations: unavailable,
  });
  expect(normalized.governing_utilization).toBeNull();
  expect(normalized.unavailable_utilizations).toEqual(unavailable);
  expect(normalized.result_envelope.engineering_status).toBe('HOLD');
});

it.each(['PASS', 'FAIL'] as const)('preserves a declared %s envelope', (status) => {
  const normalized = normalizeWebSocketDesignResult({
    success: status === 'PASS',
    flexure: { ast_required: 900, mu_lim: 140 },
    governing_utilization: 0.9,
    result_envelope: {
      schema_version: 'structural-result-envelope/v2',
      intake_status: 'VALID', calculation_status: 'COMPLETED',
      engineering_status: status, overall_status: status,
      review_status: 'QUALIFIED_REVIEW_REQUIRED', qualified_review_required: true,
      freshness_status: 'CURRENT', issues: [], result_identity: null,
    },
  });
  expect(normalized.result_envelope.engineering_status).toBe(status);
  expect(normalized.result_envelope.overall_status).toBe(status);
});
