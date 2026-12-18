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

import { useMaplibreMap } from '../use-maplibre';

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
