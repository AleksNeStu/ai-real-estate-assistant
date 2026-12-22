import { comeBack, noAnswerOf } from '../no-answer';
import en from '../../../../messages/en.json';
import pl from '../../../../messages/pl.json';
import ru from '../../../../messages/ru.json';
import { ApiError } from '@/lib/api/client';

const failure = (code?: string, retryAfter?: number) =>
  new ApiError('english text of the server', 429, undefined, undefined, { code, retryAfter });

describe('noAnswerOf', () => {
  it('names the reason and when to come back', () => {
    expect(noAnswerOf(failure('model_budget_spent', 3 * 3600), 'en')).toEqual({
      message: 'budgetSpent',
      ownKey: true,
      when: 'in 3 hours',
    });
  });

  it('offers no key to a visitor whose own key was refused', () => {
    expect(noAnswerOf(failure('own_key_refused'), 'en')?.ownKey).toBe(false);
  });

  it('leaves an error of another kind alone', () => {
    expect(noAnswerOf(failure(), 'en')).toBeNull();
    expect(noAnswerOf(failure('something_new'), 'en')).toBeNull();
    expect(noAnswerOf(new Error('down'), 'en')).toBeNull();
  });

  it('has every sentence in each language', () => {
    for (const code of [
      'model_not_configured',
      'model_budget_spent',
      'visitor_limit',
      'own_key_invalid',
      'own_key_refused',
      'own_key_limit',
      'model_unavailable',
    ]) {
      const message = noAnswerOf(failure(code), 'en')?.message as keyof typeof en.model.reasons;
      for (const catalogue of [en, pl, ru]) {
        expect(catalogue.model.reasons[message].title).toBeTruthy();
        expect(catalogue.model.reasons[message].body).toBeTruthy();
      }
    }
  });
});

describe('comeBack', () => {
  it.each([
    [30, 'en', 'in 1 minute'],
    [20 * 60, 'pl', 'za 20 minut'],
    [2 * 3600, 'ru', 'через 2 часа'],
    [86401, 'en', 'in 24 hours'],
  ])('%s seconds in %s', (seconds, locale, text) => {
    expect(comeBack(seconds, locale)).toBe(text);
  });
});
