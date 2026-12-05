import { pointInRing } from '../use-polygon-filter';

/**
 * The point-in-polygon test of the drawn area.
 *
 * The loop advanced `j` and never `i`, so the first point tested against a
 * drawn area spun forever and froze the tab.
 */
describe('pointInRing', () => {
  // A unit square, as [lon, lat] pairs.
  const square = [
    [0, 0],
    [1, 0],
    [1, 1],
    [0, 1],
  ];

  it('finds a point inside the ring', () => {
    expect(pointInRing({ lon: 0.5, lat: 0.5 }, square)).toBe(true);
  });

  it('leaves a point outside the ring out', () => {
    expect(pointInRing({ lon: 1.5, lat: 0.5 }, square)).toBe(false);
  });

  it('keeps every point when the ring is not a polygon', () => {
    expect(
      pointInRing({ lon: 9, lat: 9 }, [
        [0, 0],
        [1, 1],
      ])
    ).toBe(true);
  });
});
