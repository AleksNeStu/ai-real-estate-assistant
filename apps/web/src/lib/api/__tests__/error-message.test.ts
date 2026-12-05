import { ApiError } from '../client';
import { readableDetail, userErrorMessage } from '../error-message';

const t = (key: string) => `t:${key}`;

describe('readableDetail', () => {
  it('keeps a plain detail sentence', () => {
    expect(readableDetail(JSON.stringify({ detail: 'City is required' }), 400)).toBe(
      'City is required'
    );
  });

  it('turns a validation list into its messages, never JSON', () => {
    const body = JSON.stringify({
      detail: [
        { loc: ['body', 'limit'], msg: 'Input should be less than or equal to 100' },
        { loc: ['body', 'query'], msg: 'Field required' },
      ],
    });
    expect(readableDetail(body, 422)).toBe(
      'Input should be less than or equal to 100; Field required'
    );
  });

  it('never returns the HTML page of a proxy', () => {
    const html = '<!DOCTYPE html><html><body><h1>502 Bad Gateway</h1></body></html>';
    expect(readableDetail(html, 502)).toBe('HTTP 502');
  });

  it('falls back to the status for an empty body', () => {
    expect(readableDetail('', 500)).toBe('HTTP 500');
  });
});

describe('userErrorMessage', () => {
  it('says what happened by category, in the visitor language', () => {
    expect(userErrorMessage(new ApiError('Not authenticated', 401), t)).toBe('t:categories.auth');
    expect(userErrorMessage(new ApiError('boom', 500), t)).toBe('t:categories.server');
    expect(userErrorMessage(ApiError.networkError(), t)).toBe('t:categories.network');
  });

  it('keeps a short validation sentence from the server', () => {
    expect(userErrorMessage(new ApiError('City is required', 422), t)).toBe('City is required');
  });

  it('does not show a validation dump', () => {
    expect(userErrorMessage(new ApiError('[{"msg":"x"}]', 422), t)).toBe('t:categories.validation');
  });

  it('treats anything that is not an ApiError as unknown', () => {
    expect(userErrorMessage(new Error('TypeError: x is undefined'), t)).toBe(
      't:categories.unknown'
    );
  });
});
