import { renderHook } from '@testing-library/react';

const mockMapConstructed = jest.fn();

jest.mock('maplibre-gl', () => ({
  __esModule: true,
  default: {
    Map: class {
      constructor() {
        mockMapConstructed();
        throw new Error('Failed to initialize WebGL');
      }
    },
    AttributionControl: class {},
  },
}));

import { fitPadding, toLngLatBox, useMaplibreMap } from '../use-maplibre';

function useHarness() {
  const ref = { current: document.createElement('div') };
  return useMaplibreMap(ref, { center: [0, 0], zoom: 5, expanded: false });
}

describe('useMaplibreMap', () => {
  afterEach(() => {
    jest.restoreAllMocks();
    mockMapConstructed.mockClear();
  });

  it('marks the map unavailable when the browser has no WebGL context', () => {
    jest
      .spyOn(HTMLCanvasElement.prototype, 'getContext')
      .mockReturnValue(null as unknown as RenderingContext);

    const { result } = renderHook(() => useHarness());

    expect(result.current.unavailable).toBe(true);
    expect(result.current.map).toBeNull();
    expect(mockMapConstructed).not.toHaveBeenCalled();
  });

  it('marks the map unavailable instead of throwing when MapLibre cannot start', () => {
    jest
      .spyOn(HTMLCanvasElement.prototype, 'getContext')
      .mockReturnValue({} as unknown as RenderingContext);

    const { result } = renderHook(() => useHarness());

    expect(result.current.unavailable).toBe(true);
    expect(result.current.map).toBeNull();
    expect(mockMapConstructed).toHaveBeenCalledTimes(1);
  });
});

describe('the room a fit leaves', () => {
  it('is at least half a price chip on both sides, so no price is cut at the edge', () => {
    // 516px is the search pane on a laptop, 351px the same pane on a phone.
    for (const width of [351, 516, 1200]) {
      const padding = fitPadding(width, 600);
      expect(padding.left).toBeGreaterThanOrEqual(48);
      expect(padding.right).toBeGreaterThanOrEqual(48);
    }
  });

  it('never asks for more room than the map has', () => {
    const padding = fitPadding(120, 60);
    expect(padding.left + padding.right).toBeLessThan(120);
    expect(padding.top + padding.bottom).toBeLessThan(60);
  });
});

describe('toLngLatBox', () => {
  it('turns latitude-first bounds into the longitude-first box MapLibre reads', () => {
    expect(
      toLngLatBox([
        [50, 19],
        [54, 22],
      ])
    ).toEqual([
      [19, 50],
      [22, 54],
    ]);
    expect(toLngLatBox(null)).toBeNull();
  });
});
