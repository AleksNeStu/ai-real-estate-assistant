import { render, screen, waitFor, fireEvent } from '@testing-library/react';

import {
  GitHubStarButton,
  formatStars,
  resetStarCache,
} from '../github-star-button';
import { getRepoMeta } from '@/lib/api/meta';
import { reportOutbound } from '@/lib/attribution';

jest.mock('@/lib/api/meta', () => ({ getRepoMeta: jest.fn() }));
jest.mock('@/lib/attribution', () => ({ reportOutbound: jest.fn() }));

describe('GitHubStarButton', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    resetStarCache();
  });

  it('shows the live count in mono and links to the repository with UTM', async () => {
    (getRepoMeta as jest.Mock).mockResolvedValue({
      repo: 'AleksNeStu/ai-real-estate-assistant',
      repo_url: 'https://github.com/AleksNeStu/ai-real-estate-assistant',
      stars: 1234,
      forks: 5,
    });

    render(<GitHubStarButton slot="hero_star" medium="landing" />);

    const link = await screen.findByTestId('github-star');
    await waitFor(() => expect(screen.getByText('1.2k')).toBeInTheDocument());
    expect(screen.getByText('1.2k')).toHaveClass('font-mono');
    expect(link).toHaveAttribute(
      'href',
      expect.stringContaining('github.com/AleksNeStu/ai-real-estate-assistant?utm_source='),
    );
    expect(link.getAttribute('href')).toContain('utm_content=hero_star');
    expect(link).toHaveAttribute('target', '_blank');

    fireEvent.click(link);
    expect(reportOutbound).toHaveBeenCalledWith('github.com', 'hero_star', 'oss');
  });

  it('renders without a count when the count is unknown', async () => {
    (getRepoMeta as jest.Mock).mockRejectedValue(new Error('down'));

    render(<GitHubStarButton slot="topbar_star" medium="app" size="compact" />);

    await waitFor(() => expect(getRepoMeta).toHaveBeenCalled());
    const link = screen.getByTestId('github-star');
    expect(link.querySelector('.font-mono')).toBeNull();
  });

  it('asks the backend once for every button on the page', async () => {
    (getRepoMeta as jest.Mock).mockResolvedValue({ stars: 3, forks: 0, repo: 'a/b', repo_url: '' });

    render(
      <>
        <GitHubStarButton slot="a" medium="app" />
        <GitHubStarButton slot="b" medium="app" />
      </>,
    );

    await waitFor(() => expect(screen.getAllByText('3')).toHaveLength(2));
    expect(getRepoMeta).toHaveBeenCalledTimes(1);
  });
});

describe('formatStars', () => {
  it.each([
    [0, '0'],
    [329, '329'],
    [1000, '1k'],
    [1250, '1.3k'],
    [12400, '12k'],
  ])('%i -> %s', (count, text) => {
    expect(formatStars(count)).toBe(text);
  });
});
