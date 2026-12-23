import {
  handListingsOver,
  changeAgencyRole,
  closeAgency,
  getAgency,
  inviteToAgency,
  joinAgency,
  listColleagueProperties,
  openAgency,
  removeAgencyMember,
  seeInvitation,
  takeInvitationBack,
} from '@/lib/api';

/** What the pages of an agency ask the API for: the address, the method and the body. */

const mockFetch = jest.fn();
global.fetch = mockFetch;

function answers(body: unknown, status = 200): void {
  mockFetch.mockResolvedValue({
    ok: status < 400,
    status,
    headers: new Headers(),
    json: async () => body,
    text: async () => JSON.stringify(body),
  });
}

beforeEach(() => mockFetch.mockReset());

it.each<[string, () => Promise<unknown>, string, string, unknown]>([
  ['reads the agency', () => getAgency(), 'GET', '/agency', undefined],
  ['opens it', () => openAgency('Dom'), 'POST', '/agency', { name: 'Dom' }],
  ['makes a link', () => inviteToAgency('viewer'), 'POST', '/agency/invitations', { role: 'viewer' }],
  // The secret goes in the body: an address is written down on its way.
  ['looks at a link', () => seeInvitation('secret'), 'POST', '/agency/join/preview', { token: 'secret' }],
  ['accepts a link', () => joinAgency('secret'), 'POST', '/agency/join', { token: 'secret' }],
  [
    'changes a role',
    () => changeAgencyRole('m/1', 'owner'),
    'PATCH',
    '/agency/members/m%2F1',
    { role: 'owner' },
  ],
  [
    'hands listings over',
    () => handListingsOver('m/1', 'm2'),
    'POST',
    '/agency/members/m%2F1/hand-over',
    { to: 'm2' },
  ],
  [
    'lists what the colleagues have',
    () => listColleagueProperties(),
    'GET',
    '/agency/properties?offset=0',
    undefined,
  ],
  [
    'searches the next page of it',
    () => listColleagueProperties({ q: 'Długa' }, 50),
    'GET',
    '/agency/properties?offset=50&q=D%C5%82uga',
    undefined,
  ],
])('%s', async (_what, ask, method, path, body) => {
  answers({ asked: true });

  expect(await ask()).toEqual({ asked: true });

  const [address, request] = mockFetch.mock.calls[0];
  expect(address).toMatch(new RegExp(`${path.replace(/[?+]/g, '\\$&')}$`));
  expect(request.method).toBe(method);
  expect(request.body && JSON.parse(request.body)).toEqual(body);
});

it.each([
  ['closes the agency', () => closeAgency(), '/agency'],
  ['takes somebody out', () => removeAgencyMember('m1'), '/agency/members/m1'],
  ['takes a link back', () => takeInvitationBack('i1'), '/agency/invitations/i1'],
])('%s, and there is nothing to read in the answer', async (_what, ask, path) => {
  answers(null, 204);

  await expect(ask()).resolves.toBeUndefined();

  expect(mockFetch.mock.calls[0][0]).toMatch(new RegExp(`${path}$`));
  expect(mockFetch.mock.calls[0][1].method).toBe('DELETE');
});
