import { fireEvent, render, screen, waitFor } from '@testing-library/react';

import { shareCMAReport, stopSharingCMAReport } from '@/lib/api';
import type { CMAReport } from '@/lib/types';

import { StepExport } from '../step-export';

jest.mock('@/lib/api', () => ({
  downloadCMAPdf: jest.fn(),
  shareCMAReport: jest.fn(),
  stopSharingCMAReport: jest.fn(),
}));

const report = {
  id: 'report-1',
  comparables: [],
  created_at: '2026-12-20T10:00:00Z',
  expires_at: null,
} as unknown as CMAReport;
const link = 'http://localhost/en/cma/shared/secret';
const writeText = jest.fn();

beforeEach(() => {
  jest.resetAllMocks();
  (shareCMAReport as jest.Mock).mockResolvedValue('secret');
  Object.assign(navigator, { clipboard: { writeText } });
});

const open = (share_token?: string) =>
  render(<StepExport report={{ ...report, share_token }} onReset={jest.fn()} />);

it('copies a link the API gave, not the number of the report', async () => {
  open();
  expect(screen.queryByRole('link')).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole('button', { name: 'Copy Link' }));

  expect(await screen.findByRole('button', { name: 'Copied!' })).toBeInTheDocument();
  expect(writeText).toHaveBeenCalledWith(link);
  expect(screen.getByRole('link', { name: link })).toHaveAttribute('href', link);
});

it('leaves the link on the page when the browser refuses the clipboard', async () => {
  writeText.mockRejectedValue(new Error('denied'));
  open();

  fireEvent.click(screen.getByRole('button', { name: 'Copy Link' }));

  expect(await screen.findByRole('link', { name: link })).toBeInTheDocument();
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('turns the link off', async () => {
  open('secret');

  fireEvent.click(screen.getByRole('button', { name: 'Turn the link off' }));

  await waitFor(() => expect(screen.queryByRole('link')).not.toBeInTheDocument());
  expect(stopSharingCMAReport).toHaveBeenCalledWith('report-1');
});

it('keeps showing a link that could not be turned off', async () => {
  (stopSharingCMAReport as jest.Mock).mockRejectedValue(new Error('down'));
  open('secret');

  fireEvent.click(screen.getByRole('button', { name: 'Turn the link off' }));

  expect(await screen.findByRole('alert')).toHaveTextContent('was not changed');
  expect(screen.getByRole('link', { name: link })).toBeInTheDocument();
});
