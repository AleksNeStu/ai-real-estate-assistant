import { render, screen } from '@testing-library/react';

import { StillMap, stillPosition, STILLS } from '../still-map';

describe('the still of the map', () => {
  it('puts the centre of the capture in the centre of the picture', () => {
    for (const name of ['krakow', 'poland'] as const) {
      const [lon, lat] = STILLS[name].center;
      const { left, top } = stillPosition(name, lon, lat);
      expect(left).toBeCloseTo(50);
      expect(top).toBeCloseTo(50);
    }
  });

  it('keeps north up and east right, and every Polish city inside the frame', () => {
    const gdansk = stillPosition('poland', 18.65, 54.35);
    const krakow = stillPosition('poland', 19.94, 50.06);
    const lublin = stillPosition('poland', 22.57, 51.25);
    const poznan = stillPosition('poland', 16.93, 52.41);
    expect(gdansk.top).toBeLessThan(krakow.top);
    expect(lublin.left).toBeGreaterThan(poznan.left);
    for (const { left, top } of [gdansk, krakow, lublin, poznan]) {
      expect(left).toBeGreaterThan(5);
      expect(left).toBeLessThan(95);
      expect(top).toBeGreaterThan(5);
      expect(top).toBeLessThan(95);
    }
  });

  it('names itself, draws its marks as text and credits the map data', () => {
    render(
      <StillMap
        name="krakow"
        label="Kraków"
        marks={[{ key: 'a', lon: 19.92, lat: 50.07, content: <span>PLN 517,000</span> }]}
      />
    );
    expect(screen.getByRole('img', { name: 'Kraków' })).toHaveTextContent('PLN 517,000');
    expect(screen.getByText(/OpenStreetMap/)).toBeInTheDocument();
  });
});
