import { render, screen } from '@testing-library/react';

import { MapShell } from '../map-shell';

const frame = (expanded: boolean) => (
  <MapShell
    testId="map"
    title="Map"
    ariaLabel="Map"
    expanded={expanded}
    onExpandedChange={jest.fn()}
  >
    <div />
  </MapShell>
);

describe('MapShell', () => {
  it('counts its layers inside itself, so none lies over the menu of the page', () => {
    render(frame(false));

    expect(screen.getByTestId('map')).toHaveClass('isolate');
  });

  it('covers the page only when the visitor opens it in full', () => {
    render(frame(true));

    expect(screen.getByTestId('map')).toHaveClass('fixed', 'inset-0');
  });
});
