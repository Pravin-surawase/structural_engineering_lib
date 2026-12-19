import { describe, it, expect, vi, beforeEach } from 'vitest';
import { act, render, screen, fireEvent } from '@testing-library/react';
import React from 'react';
import { ParetoPanel } from '../design/ParetoPanel';
import { resolveComparisonDepthOffsetMm } from '../design/comparisonDepth';

// Mock lucide-react icons
vi.mock('lucide-react', () => ({
  Loader2: (props: any) => React.createElement('svg', { 'data-testid': 'loader-icon', ...props }),
  Sparkles: (props: any) => React.createElement('svg', { 'data-testid': 'sparkles-icon', ...props }),
  DollarSign: (props: any) => React.createElement('svg', { ...props }),
  Zap: (props: any) => React.createElement('svg', { ...props }),
  Feather: (props: any) => React.createElement('svg', { ...props }),
  CheckCircle: (props: any) => React.createElement('svg', { ...props }),
  XCircle: (props: any) => React.createElement('svg', { ...props }),
  ChevronDown: (props: any) => React.createElement('svg', { ...props }),
  ChevronRight: (props: any) => React.createElement('svg', { ...props }),
}));

// Mock design store
const mockApplyParetoProposal = vi.fn();
vi.mock('../../store/designStore', () => ({
  useDesignStore: vi.fn(() => ({ applyParetoProposal: mockApplyParetoProposal })),
}));

// Mock useParetoDesign hook — controls per test
const mockMutate = vi.fn();
let mockHookReturn: any = {
  mutate: mockMutate,
  data: null,
  isPending: false,
  error: null,
};

vi.mock('../../hooks/useParetoDesign', () => ({
  useParetoDesign: () => mockHookReturn,
}));

beforeEach(() => {
  mockMutate.mockClear();
  mockApplyParetoProposal.mockClear();
  mockHookReturn = {
    mutate: mockMutate,
    data: null,
    isPending: false,
    error: null,
  };
});

const defaultProps = { spanMm: 5000, muKnm: 150, vuKn: 80, effectiveDepthOffsetMm: 68 };

describe('ParetoPanel', () => {
  it('renders the Find Alternatives button in initial state', () => {
    render(React.createElement(ParetoPanel, defaultProps));
    expect(screen.getByText('Find Alternatives')).toBeInTheDocument();
  });

  it('calls mutate when Find Alternatives is clicked', () => {
    render(React.createElement(ParetoPanel, defaultProps));
    fireEvent.click(screen.getByText('Find Alternatives'));
    expect(mockMutate).toHaveBeenCalledWith({
      span_mm: 5000,
      mu_knm: 150,
      vu_kn: 80,
      cover_mm: 68,
      max_candidates: 50,
    }, expect.objectContaining({ onSuccess: expect.any(Function) }));
  });

  it('shows loading state when isPending is true', () => {
    mockHookReturn = {
      mutate: mockMutate,
      data: null,
      isPending: true,
      error: null,
    };
    render(React.createElement(ParetoPanel, defaultProps));
    expect(screen.getByText('Finding alternatives...')).toBeInTheDocument();
  });

  it('shows error state when error is present', () => {
    mockHookReturn = {
      mutate: mockMutate,
      data: null,
      isPending: false,
      error: new Error('Network failure'),
    };
    render(React.createElement(ParetoPanel, defaultProps));
    expect(screen.getByText(/Optimization failed.*Network failure/)).toBeInTheDocument();
  });

  it('displays results after successful fetch', () => {
    const mockData = {
      pareto_front: [
        {
          b_mm: 300,
          D_mm: 500,
          d_mm: 460,
          fck_nmm2: 25,
          fy_nmm2: 500,
          ast_required: 942,
          ast_provided: 981,
          bar_config: '4-16mm',
          cost: 12500,
          steel_weight_kg: 7.7,
          utilization: 0.85,
          flexural_utilization: 0.85,
          shear_utilization: 0.42,
          stirrup_utilization: 0.25,
          shear_tau_v_nmm2: 1.18,
          shear_tau_c_nmm2: 0.62,
          shear_tau_c_max_nmm2: 2.8,
          stirrup_spacing_mm: 200,
          shear_reinforcement_area_mm2: 100.53,
          is_safe: true,
          governing_clauses: ['Cl 38.1'],
          rank: 1,
          crowding_distance: Infinity,
        },
      ],
      pareto_count: 1,
      tested_candidates: 50,
      untested_sections: 94,
      total_candidates: 20,
      objectives_used: ['cost', 'utilization'],
      computation_time_sec: 0.42,
      best_by_cost: null,
      best_by_utilization: null,
      best_by_weight: null,
      limitations: [
        'Torsion and torsion-shear interaction are not evaluated.',
        'Serviceability is not evaluated.',
      ],
    };

    mockHookReturn = {
      mutate: mockMutate,
      data: mockData,
      isPending: false,
      error: null,
    };
    mockMutate.mockImplementationOnce((_request, options) => act(() => options.onSuccess(mockData)));
    render(React.createElement(ParetoPanel, defaultProps));
    fireEvent.click(screen.getByText('Find Alternatives'));
    expect(screen.getByText(/1 Alternative Design/)).toBeInTheDocument();
    expect(screen.getByText('0.42s')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /alternative design/i }));
    expect(screen.getByText(/20 of 50 proposals passed/)).toHaveTextContent('94 section and grade combinations remain untested');
    fireEvent.click(screen.getByRole('button', { name: 'Apply dimensions' }));
    expect(mockApplyParetoProposal).toHaveBeenCalledWith({
      width: 300,
      depth: 500,
      effective_depth: 460,
      fck: 25,
      fy: 500,
    });
  });

  it('returns null when no data, not pending, and no error but data has been cleared', () => {
    // This simulates the case where data was previously set then cleared
    mockHookReturn = {
      mutate: mockMutate,
      data: undefined,
      isPending: false,
      error: null,
    };
    // Trigger the "no data" path — should show Find Alternatives button
    // since !data && !isPending && !error
    render(React.createElement(ParetoPanel, defaultProps));
    expect(screen.getByText('Find Alternatives')).toBeInTheDocument();
  });

  it('holds a proposal after comparison inputs change', () => {
    const result = {
      pareto_front: [], pareto_count: 0, total_candidates: 0, objectives_used: [],
      computation_time_sec: 0.1, best_by_cost: null, best_by_utilization: null,
      best_by_weight: null, limitations: [],
    };
    mockMutate.mockImplementationOnce((_request, options) => act(() => options.onSuccess(result)));
    const { rerender } = render(React.createElement(ParetoPanel, defaultProps));
    fireEvent.click(screen.getByText('Find Alternatives'));
    rerender(React.createElement(ParetoPanel, { ...defaultProps, effectiveDepthOffsetMm: 70 }));
    fireEvent.click(screen.getByRole('button', { name: /0 Alternative Designs/i }));
    expect(screen.getByText(/Comparison inputs changed after these alternatives/i)).toBeInTheDocument();
  });

  it('uses the physical depth basis for legacy screening offset', () => {
    expect(resolveComparisonDepthOffsetMm({
      depthMm: 500,
      clearCoverMm: 50,
      stirrupDiameterMm: 8,
      mainBarDiameterMm: 20,
    })).toBe(68);
    expect(resolveComparisonDepthOffsetMm({
      depthMm: 500,
      effectiveDepthMm: 430,
      clearCoverMm: 50,
      stirrupDiameterMm: 8,
      mainBarDiameterMm: 20,
    })).toBe(70);
  });
});
