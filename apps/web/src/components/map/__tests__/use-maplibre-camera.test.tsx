import { act, renderHook } from '@testing-library/react';

/**
 * The camera of the shared map: it shows its box, shows it again when the
 * container changes size, and lets go once the visitor moves the map.
 */
type Handler = (event: { originalEvent?: unknown }) => void;
const mockHandlers: Record<string, Handler[]> = {};
const mockFitBounds = jest.fn();
const mockSetStyle = jest.fn();

jest.mock('maplibre-gl', () => ({
  __esModule: true,
  default: {
    Map: class {
      container: HTMLElement;
      cooperativeGestures = { enable: jest.fn(), disable: jest.fn() };
      constructor(options: { container: HTMLElement }) {
        this.container = options.container;
      }
      on(name: string, handler: Handler) {
        (mockHandlers[name] ??= []).push(handler);
      }
      getContainer() {
        return this.container;
      }
      fitBounds(...args: unknown[]) {
        mockFitBounds(...args);
      }
      setStyle(...args: unknown[]) {
        mockSetStyle(...args);
      }
      resize() {}
      remove() {}
      zoomIn() {}
      zoomOut() {}
    },
  },
}));

import { useMaplibreMap, type LngLatBox } from '../use-maplibre';

const POLAND: LngLatBox = [
  [16.9, 50],
  [22.6, 54.4],
];
const WARSAW: LngLatBox = [
  [20.9, 52.1],
  [21.1, 52.3],
];

let resize: () => void = () => {};
const container = document.createElement('div');
const ref = { current: container };

function mount(bounds: LngLatBox) {
  return renderHook(
    ({ box }: { box: LngLatBox }) =>
      useMaplibreMap(ref, { center: [19, 52], zoom: 5, expanded: false, bounds: box }),
    { initialProps: { box: bounds } }
  );
}

describe('the camera of the shared map', () => {
  const RealObserver = global.ResizeObserver;

  beforeEach(() => {
    mockFitBounds.mockClear();
    mockSetStyle.mockClear();
    for (const name of Object.keys(mockHandlers)) delete mockHandlers[name];
    jest
      .spyOn(HTMLCanvasElement.prototype, 'getContext')
      .mockReturnValue({} as unknown as RenderingContext);
    global.ResizeObserver = class {
      constructor(callback: () => void) {
        resize = callback;
      }
      observe() {}
      unobserve() {}
      disconnect() {}
    } as unknown as typeof ResizeObserver;
  });

  afterEach(() => {
    jest.restoreAllMocks();
    global.ResizeObserver = RealObserver;
  });

  it('opens on its box and returns to it when the container changes size', () => {
    mount(POLAND);
    expect(mockFitBounds).toHaveBeenLastCalledWith(POLAND, expect.anything());

    mockFitBounds.mockClear();
    act(() => resize());
    expect(mockFitBounds).toHaveBeenCalledWith(
      POLAND,
      expect.objectContaining({ animate: false })
    );
  });

  it('leaves the view alone on a resize once the visitor has moved the map', () => {
    mount(POLAND);
    act(() => mockHandlers.movestart.forEach((handler) => handler({ originalEvent: {} })));

    mockFitBounds.mockClear();
    act(() => resize());
    expect(mockFitBounds).not.toHaveBeenCalled();
  });

  it('follows a new box even after a gesture', () => {
    const { rerender } = mount(POLAND);
    act(() => mockHandlers.movestart.forEach((handler) => handler({ originalEvent: {} })));

    rerender({ box: WARSAW });
    expect(mockFitBounds).toHaveBeenLastCalledWith(WARSAW, expect.anything());
  });

  it('does not load the style twice on mount', () => {
    mount(POLAND);
    expect(mockSetStyle).not.toHaveBeenCalled();
  });
});
