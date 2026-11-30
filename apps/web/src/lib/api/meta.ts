/**
 * The repository behind this deployment: its address, its stars, its forks.
 *
 * The backend asks GitHub once an hour and never fails the request; a count
 * it could not read is `null`, and the star button renders without it.
 */

import { getApiUrl, buildHeaders, safeFetch, handleResponse } from './client';

export interface RepoMeta {
  repo: string;
  repo_url: string;
  stars: number | null;
  forks: number | null;
}

export async function getRepoMeta(): Promise<RepoMeta> {
  const response = await safeFetch(`${getApiUrl()}/meta/repo`, {
    method: 'GET',
    headers: buildHeaders(),
  });
  return handleResponse<RepoMeta>(response);
}
