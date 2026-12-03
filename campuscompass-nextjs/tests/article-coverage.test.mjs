import test from 'node:test';
import assert from 'node:assert/strict';
import { chat } from './load-chat.mjs';
const { KNOWLEDGE, retrieve, localAnswer } = chat;

test('All curated articles include a substantive evidence passage, formatted answer and official source', () => {
  assert.equal(KNOWLEDGE.length, 47);
  for (const article of KNOWLEDGE) {
    if (article.intent !== 'study_skills' && article.intent !== 'career_readiness') {
      assert.ok(article.passage.split(' ').length >= 65, `${article.id}: short passage`);
    }
    assert.ok(article.answer.split(' ').length >= (article.intent === 'study_skills' || article.intent === 'career_readiness' ? 35 : 75), `${article.id}: short answer`);
    assert.match(article.url, /^https:\/\//, article.id);
    if (article.intent !== 'study_skills' && article.intent !== 'career_readiness') assert.ok(article.followUps.length >= 2, `${article.id}: no follow-ups`);
    assert.equal(article.updated, '2026-12-02', article.id);
  }
});
test('Friendly follow-ups keep university context and do not expose personal records', () => {
  const registrationHistory = [
    { role: 'user', content: 'I want to register for classes' },
    { role: 'assistant', content: 'Here are the registration steps.' }
  ];
  const held = localAnswer('What if I have a hold?', registrationHistory);
  assert.match(held.answer, /registration hold/i);
  assert.match(held.answer, /To-Do List/);
  assert.match(localAnswer('My Social Security number is 123-45-6789').answer, /private identifiers/i);
});
