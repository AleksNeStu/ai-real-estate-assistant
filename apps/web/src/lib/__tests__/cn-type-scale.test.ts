import { cn } from '@/lib/utils';

describe('cn and the type scale', () => {
  it('keeps a scale size next to a colour', () => {
    expect(cn('text-micro', 'text-success')).toBe('text-micro text-success');
    expect(cn('text-annot text-muted-foreground')).toBe('text-annot text-muted-foreground');
  });

  it('lets a later scale size replace an earlier one', () => {
    expect(cn('text-app', 'text-label')).toBe('text-label');
    expect(cn('text-sm', 'text-annot')).toBe('text-annot');
  });

  it('knows the measures', () => {
    expect(cn('max-w-page', 'max-w-read')).toBe('max-w-read');
  });
});
