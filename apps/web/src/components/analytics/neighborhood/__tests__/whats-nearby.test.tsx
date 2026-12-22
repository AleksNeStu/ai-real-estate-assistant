import { render, screen } from '@testing-library/react';

import type { NeighborhoodQualityResult } from '@/lib/types';

import { WhatsNearbySection } from '../whats-nearby-section';

const result = {
  property_id: 'p1',
  nearby_pois: {
    schools: [
      { name: 'Unmeasured school' },
      { name: 'Far school', distance_m: 1400 },
      { name: 'Near school', distance_m: 350 },
    ],
  },
} as unknown as NeighborhoodQualityResult;

it('shows the distance the API measured, nearest first', () => {
  render(<WhatsNearbySection result={result} />);

  const names = screen
    .getAllByText(/ school$/)
    .map((node) => node.textContent)
    .slice(-3);
  expect(names).toEqual(['Near school', 'Far school', 'Unmeasured school']);
  expect(screen.getAllByText(/350/).length).toBeGreaterThan(0);
  expect(screen.getByText(/1\.4/)).toBeInTheDocument();
});
