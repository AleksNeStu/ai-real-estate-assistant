import { act, render } from '@testing-library/react';

import {
  CtrlWheelZoom,
  ResizeSync,
  TILE_MAX_SERVER_ZOOM,
  tileLayerOptions,
} from '../map-gestures';

/**
 * The map's answer to the wheel and to a change of size.
 *
 * A plain wheel over the map scrolls the page; Ctrl/⌘ + wheel zooms the map
 * around the pointer and stops the browser's own page zoom. A container that
 * changes size is re-measured.
 */

const fakeMap = {
  container: null as unknown as HTMLDivElement,
  setZoomAround: jest.fn(),
  mouseEventToContainerPoint: jest.fn((event: MouseEvent) => ({ x: event.clientX, y: event.clientY })),
  getZoom: jest.fn(() => 12),
  getContainer: jest.fn(() => fakeMap.container),
  invalidateSize: jest.fn(),
};

jest.mock('react-leaflet', () => ({
  useMap: () => {
    if (!fakeMap.container) {
      fakeMap.container = document.createElement('div');
    }
    return fakeMap;
  },
}));

describe('tileLayerOptions', () => {
  it('asks the tile server for the plain tiles by default', () => {
    expect(tileLayerOptions(false)).toEqual({
      tileSize: 256,
      zoomOffset: 0,
      maxZoom: TILE_MAX_SERVER_ZOOM,
    });
  });

  it('asks for the next zoom as four half-size tiles on a retina screen', () => {
    expect(tileLayerOptions(true)).toEqual({
      tileSize: 128,
      zoomOffset: 1,
      maxZoom: TILE_MAX_SERVER_ZOOM - 1,
    });
  });
});

describe('CtrlWheelZoom', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    fakeMap.container = document.createElement('div');
  });

  it('zooms the map around the pointer when Ctrl is held', () => {
    render(<CtrlWheelZoom />);

    const event = new WheelEvent('wheel', {
      deltaY: -100,
      ctrlKey: true,
      clientX: 40,
      clientY: 60,
      cancelable: true,
    });
    act(() => {
      fakeMap.container.dispatchEvent(event);
    });

    expect(event.defaultPrevented).toBe(true);
    expect(fakeMap.setZoomAround).toHaveBeenCalledWith({ x: 40, y: 60 }, 13, { animate: false });
  });

  it('zooms out on a downward Ctrl + wheel', () => {
    render(<CtrlWheelZoom />);

    const event = new WheelEvent('wheel', {
      deltaY: 100,
      metaKey: true,
      cancelable: true,
    });
    act(() => {
      fakeMap.container.dispatchEvent(event);
    });

    expect(event.defaultPrevented).toBe(true);
    expect(fakeMap.setZoomAround).toHaveBeenCalledWith(expect.anything(), 11, { animate: false });
  });

  it('leaves a plain wheel to scroll the page', () => {
    render(<CtrlWheelZoom />);

    const event = new WheelEvent('wheel', { deltaY: 100, cancelable: true });
    act(() => {
      fakeMap.container.dispatchEvent(event);
    });

    expect(event.defaultPrevented).toBe(false);
    expect(fakeMap.setZoomAround).not.toHaveBeenCalled();
  });

  it('stops listening when it unmounts', () => {
    const { unmount } = render(<CtrlWheelZoom />);
    unmount();

    const event = new WheelEvent('wheel', { deltaY: -100, ctrlKey: true, cancelable: true });
    act(() => {
      fakeMap.container.dispatchEvent(event);
    });

    expect(fakeMap.setZoomAround).not.toHaveBeenCalled();
  });
});

describe('ResizeSync', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    fakeMap.container = document.createElement('div');
  });

  it('re-measures the map when its container changes size', () => {
    let observerCallback: (() => void) | null = null;
    const observe = jest.fn();
    const disconnect = jest.fn();
    const original = globalThis.ResizeObserver;
    globalThis.ResizeObserver = class {
      constructor(callback: () => void) {
        observerCallback = callback;
      }
      observe = observe;
      disconnect = disconnect;
      unobserve = jest.fn();
    } as unknown as typeof ResizeObserver;

    const frames: FrameRequestCallback[] = [];
    const raf = jest
      .spyOn(window, 'requestAnimationFrame')
      .mockImplementation((callback: FrameRequestCallback) => {
        frames.push(callback);
        return frames.length;
      });

    try {
      const { unmount } = render(<ResizeSync />);

      expect(observe).toHaveBeenCalledWith(fakeMap.container);
      expect(fakeMap.invalidateSize).not.toHaveBeenCalled();

      act(() => {
        observerCallback?.();
        frames.splice(0).forEach((callback) => callback(0));
      });

      expect(fakeMap.invalidateSize).toHaveBeenCalledWith({ animate: false });

      unmount();
      expect(disconnect).toHaveBeenCalled();
    } finally {
      raf.mockRestore();
      globalThis.ResizeObserver = original;
    }
  });
});
