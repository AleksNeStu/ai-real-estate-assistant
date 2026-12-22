/**
 * @jest-environment node
 *
 * The generated types are the ones the committed contract describes. The
 * comparison itself is `lib/api/contract.ts`, checked by the type check.
 */

import { execFileSync } from 'node:child_process';
import { join } from 'node:path';

it('the generated types match docs/api/openapi.json', () => {
  const web = join(__dirname, '../../../..');

  const output = execFileSync(
    process.execPath,
    [
      '../../packages/cli/scripts/generate-types.mjs',
      '--all',
      '--check',
      '--out',
      'src/lib/api/generated/openapi.ts',
    ],
    { cwd: web, encoding: 'utf-8' }
  );

  expect(output).toContain('match the contract');
});
