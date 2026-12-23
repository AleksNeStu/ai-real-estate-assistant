import * as valuations from '../deed-valuations';
import * as workspace from '../workspace';

jest.mock('../workspace', () => ({ send: jest.fn(), sendFile: jest.fn() }));
const send = workspace.send as jest.Mock;

it('names the report and the deed in the address and says the rest in the body', () => {
  const flat = { city: 'Kraków', street: '', number: '', area_sqm: 50, market: 'any' as const };
  void valuations.createValuation(flat);
  void valuations.listValuations();
  void valuations.getValuation('a/b');
  void valuations.leaveDeedOut('1', 'd/2', 'A share');
  void valuations.takeDeedBackIn('1', 'd/2');
  void valuations.shareValuation('1');
  void valuations.stopSharingValuation('1');
  void valuations.deleteValuation('1');
  void valuations.getBrand();
  void valuations.updateBrand({ company: 'Dom' });
  void valuations.removeBrandLogo();

  expect(send.mock.calls).toEqual([
    ['/me/valuations', 'POST', flat],
    ['/me/valuations?offset=0'],
    ['/me/valuations/a%2Fb'],
    ['/me/valuations/1/left-out/d%2F2', 'PUT', { reason: 'A share' }],
    ['/me/valuations/1/left-out/d%2F2', 'DELETE'],
    ['/me/valuations/1/share', 'POST'],
    ['/me/valuations/1/share', 'DELETE'],
    ['/me/valuations/1', 'DELETE'],
    ['/me/brand'],
    ['/me/brand', 'PUT', { company: 'Dom' }],
    ['/me/brand/logo', 'DELETE'],
  ]);
});

it('sends the logo as a file', () => {
  const file = new File(['x'], 'logo.png');
  void valuations.setBrandLogo(file);

  expect(workspace.sendFile).toHaveBeenCalledWith('/me/brand/logo', file, {}, 'PUT');
});
