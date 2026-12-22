import { fireEvent, render, screen, waitFor } from '@testing-library/react';

import { useAuth } from '@/contexts/AuthContext';
import { deleteAccount, downloadMyData } from '@/lib/api';

import { YourData } from '../your-data';

jest.mock('@/lib/api', () => ({ deleteAccount: jest.fn(), downloadMyData: jest.fn() }));
jest.mock('@/contexts/AuthContext', () => ({ useAuth: jest.fn() }));
const push = jest.fn();
jest.mock('@/i18n/navigation', () => ({ useRouter: () => ({ push }) }));

const logout = jest.fn();

beforeEach(() => {
  jest.resetAllMocks();
  (useAuth as jest.Mock).mockReturnValue({ logout });
  URL.createObjectURL = jest.fn(() => 'blob:data');
  URL.revokeObjectURL = jest.fn();
});

const openDialog = () => {
  render(<YourData userEmail="anna@example.com" />);
  fireEvent.click(screen.getByRole('button', { name: 'Delete my account' }));
  return screen.getByRole('button', { name: 'Delete for good' });
};
const type = (value: string) =>
  fireEvent.change(screen.getByLabelText(/anna@example.com/), { target: { value } });

it('downloads the data at once', async () => {
  (downloadMyData as jest.Mock).mockResolvedValue(new Blob(['{}']));
  render(<YourData userEmail="anna@example.com" />);

  fireEvent.click(screen.getByRole('button', { name: 'Download my data' }));

  await waitFor(() => expect(URL.createObjectURL).toHaveBeenCalled());
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('says when the download failed', async () => {
  (downloadMyData as jest.Mock).mockRejectedValue(new Error('down'));
  render(<YourData userEmail="anna@example.com" />);

  fireEvent.click(screen.getByRole('button', { name: 'Download my data' }));

  expect(await screen.findByRole('alert')).toBeInTheDocument();
});

it('deletes only after the address was typed', async () => {
  const confirm = openDialog();
  expect(confirm).toBeDisabled();
  type('someone@example.com');
  expect(confirm).toBeDisabled();

  type('Anna@example.com');
  fireEvent.click(confirm);

  await waitFor(() => expect(push).toHaveBeenCalledWith('/'));
  expect(deleteAccount).toHaveBeenCalledWith('Anna@example.com');
  expect(logout).toHaveBeenCalled();
});

it('keeps the person signed in when the deletion failed', async () => {
  (deleteAccount as jest.Mock).mockRejectedValue(new Error('down'));
  const confirm = openDialog();
  type('anna@example.com');

  fireEvent.click(confirm);

  expect(await screen.findByRole('alert')).toBeInTheDocument();
  expect(logout).not.toHaveBeenCalled();
});
