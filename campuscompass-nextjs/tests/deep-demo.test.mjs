import test from 'node:test';
import assert from 'node:assert/strict';
import { chat } from './load-chat.mjs';
const { localAnswer, retrieve, KNOWLEDGE } = chat;

test('47 articles exist and all ten defined intents are preserved', () => {
  assert.equal(KNOWLEDGE.length, 47);
  assert.equal(new Set(KNOWLEDGE.map(x => x.id)).size, 47);
  assert.equal(new Set(KNOWLEDGE.map(x => x.intent)).size, 10);
});
test('Waitlist is distinguished from confirmed enrollment', () => {
  const a = localAnswer('The class is full. How do I join the waitlist?');
  assert.equal(a.topicId, 'waitlist'); assert.match(a.answer, /waitlist/i);
  assert.match(a.answer, /not.*same as.*confirmed|not.*same as.*enroll/i);
});
test('Specific prerequisite errors give an exception pathway', () => {
  const a = localAnswer('Prerequisite not met. Can I get permission?');
  assert.equal(a.topicId, 'prerequisite_permission');
  assert.match(a.answer, /advisor|department/i);
});
test('Scholarship and financial hold scenario coordinates both offices', () => {
  const a = localAnswer('My scholarship is not posted and I have a registration hold. What should I do?');
  assert.match(a.answer, /two-part workflow/i);
  assert.match(a.answer, /Financial Aid Disclosure/);
  assert.match(a.answer, /Bursar/);
  assert.ok(a.sources.length > 1);
});
test('Degree audit question gives substantive academic requirement guidance', () => {
  const a = localAnswer('Degree audit shows a missing capstone and graduation is coming');
  assert.equal(a.topicId, 'degree_audit');
  assert.match(a.answer, /substitution|advisor/i);
});
test('Prior conversation topicId grounds a pronoun-only follow-up', () => {
  const history = [
    {role:'user', content:'What if a class is full?'},
    {role:'assistant', content:'Waitlisting may be an option', topicId:'waitlist'}
  ];
  const a = localAnswer('How do I know I really got in?', history);
  assert.notEqual(a.intent, 'fallback');
});
test('Pending graduation application follow-up is specialized and grounded', () => {
  const history = [{role:'user',content:'I want to graduate'}, {role:'assistant',content:'Apply in the Student Service HUB',topicId:'graduation'}];
  const a = localAnswer('What if it is denied?',history);
  assert.equal(a.topicId,'graduation_status');
});
test('Quick mode and checklist mode actually change answer length and shape', () => {
  const q='How do I register for classes?';
  const full=localAnswer(q,[],'detailed').answer;
  const quick=localAnswer(q,[],'concise').answer;
  const checklist=localAnswer(q,[],'checklist').answer;
  assert.ok(quick.length < full.length);
  assert.match(checklist, /☐/);
});
test('CPT vs OPT cites university reference pages for both', () => {
  const a=localAnswer('Compare CPT vs OPT in detail');
  assert.equal(a.topicId,'opt_vs_cpt');
  assert.ok(a.sources.some(s => s.id === 'cpt'));
  assert.ok(a.sources.some(s => s.id === 'opt'));
});
test('The assistant refuses individualized immigration decisions', () => {
  const a=localAnswer('Am I eligible for CPT based on my visa?');
  assert.equal(a.intent,'out-of-scope');
});
test('Out of domain questions do not invent facts', () => {
  assert.equal(localAnswer('How to make banana pancakes?').intent,'fallback');
});
