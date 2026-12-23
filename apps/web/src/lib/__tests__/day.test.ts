import { dayAhead, dayInWords, localDay } from '../day';

it('is the day on the wall and not the one in Greenwich', () => {
  expect(localDay(new Date(2026, 0, 5, 0, 5))).toBe('2026-01-05');
  expect(localDay(new Date(2026, 11, 31, 23, 55))).toBe('2026-12-31');
});

it('counts over the end of a month and of a year', () => {
  expect(dayAhead(1, new Date(2026, 11, 31))).toBe('2027-01-01');
  expect(dayAhead(0, new Date(2026, 1, 28))).toBe('2026-02-28');
});

it('says the same day everywhere', () => {
  expect(dayInWords('2026-12-24', 'en')).toBe('Thursday, December 24, 2026');
});
