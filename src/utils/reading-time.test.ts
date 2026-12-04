import { describe, it } from 'node:test';
import assert from 'node:assert/strict';

import { readingTime } from './reading-time.ts';

describe('readingTime', () => {
  it('counts Chinese characters instead of whitespace tokens', () => {
    const text = '机'.repeat(400);
    assert.equal(readingTime(text).words, 400);
    assert.equal(readingTime(text).minutes, 1);
  });

  it('counts Latin words at 220 wpm', () => {
    const text = Array.from({ length: 440 }, (_, i) => `word${i}`).join(' ');
    assert.equal(readingTime(text).words, 440);
    assert.equal(readingTime(text).minutes, 2);
  });

  it('adds the CJK and Latin components for mixed text', () => {
    const text = `${'中'.repeat(400)} ${Array.from({ length: 220 }, (_, i) => `w${i}`).join(' ')}`;
    assert.equal(readingTime(text).words, 620);
    assert.equal(readingTime(text).minutes, 2);
  });

  it('ignores fenced code blocks', () => {
    const text = `${'中'.repeat(400)}\n\`\`\`js\n${'code '.repeat(1000)}\n\`\`\``;
    assert.equal(readingTime(text).words, 400);
    assert.equal(readingTime(text).minutes, 1);
  });

  it('strips HTML tags but keeps their text content', () => {
    const text = `${'中'.repeat(400)}<p>${'x'.repeat(1000)}</p>`;
    assert.equal(readingTime(text).words, 401);
    assert.equal(readingTime(text).minutes, 2);
  });

  it('never returns less than one minute', () => {
    assert.equal(readingTime('短').minutes, 1);
  });
});
