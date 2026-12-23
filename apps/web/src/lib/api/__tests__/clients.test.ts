import * as clients from '../clients';
import * as workspace from '../workspace';

jest.mock('../workspace', () => ({ send: jest.fn() }));
const send = workspace.send as jest.Mock;

beforeEach(() => jest.resetAllMocks());

it('asks for today by the clock of this computer', () => {
  const now = new Date(2026, 11, 23, 23, 30);
  jest.spyOn(now, 'getTimezoneOffset').mockReturnValue(-60);

  void clients.getToday(now);

  expect(send).toHaveBeenCalledWith('/me/today?day=2026-12-23&utc_offset=60');
});

it('leaves out of a search what was not asked for', () => {
  void clients.listClients();
  void clients.listClients('łoś & co', 'won', 50);

  expect(send.mock.calls).toEqual([
    ['/me/clients?offset=0'],
    ['/me/clients?offset=50&q=%C5%82o%C5%9B+%26+co&status=won'],
  ]);
});

it('names the client in the address and says the rest in the body', () => {
  void clients.getClient('a/b');
  void clients.createClient({ name: 'Ewa', status: 'won' });
  void clients.updateClient('1', { phone: null });
  void clients.planNextStep('1', { status: 'lost' });
  void clients.answerClient('1', { status: 'lost', text: 'Hi' });
  void clients.addClientNote('1', 'Hi');
  void clients.deleteClientNote('1', '2');
  void clients.deleteClient('1');
  void clients.setClientWants('1', { cities: [] } as never);
  void clients.getClientMatches('1');

  expect(send.mock.calls).toEqual([
    ['/me/clients/a%2Fb'],
    ['/me/clients', 'POST', { name: 'Ewa', status: 'won' }],
    ['/me/clients/1', 'PATCH', { phone: null }],
    ['/me/clients/1/next-step', 'PUT', { status: 'lost' }],
    ['/me/clients/1/answered', 'POST', { status: 'lost', text: 'Hi' }],
    ['/me/clients/1/notes', 'POST', { text: 'Hi' }],
    ['/me/clients/1/notes/2', 'DELETE'],
    ['/me/clients/1', 'DELETE'],
    ['/me/clients/1/wants', 'PUT', { cities: [] }],
    ['/me/clients/1/matches'],
  ]);
});
