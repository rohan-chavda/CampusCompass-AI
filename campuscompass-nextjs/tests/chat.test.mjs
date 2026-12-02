import test from 'node:test';
import assert from 'node:assert/strict';
import { chat } from './load-chat.mjs';
const { classify, retrieve, localAnswer, KNOWLEDGE } = chat;

test('Knowledge base contains at least 8 distinct user intents', () => {
  assert.ok(KNOWLEDGE.length >= 8);
  assert.ok(new Set(KNOWLEDGE.map(d => d.intent)).size >= 8);
  assert.ok(KNOWLEDGE.every(d => d.url.startsWith('https://www.nyit.edu/') && d.passage && d.shortAnswer));
});
test('Registration question is sourced', () => {
  const answer = localAnswer('How do I register for classes?');
  assert.equal(answer.intent, 'Course registration');
  assert.ok(answer.answer.includes('Student Service HUB'));
  assert.ok(answer.sources.length > 0);
});
test('CPT routes to appropriate document', () => {
  assert.equal(retrieve('How can I obtain CPT authorization?').matches[0].id, 'cpt');
});
test('OPT routes to appropriate document', () => {
  assert.equal(retrieve('What is OPT?').matches[0].id, 'opt');
});
test('Unknown subjects trigger a safe fallback', () => {
  const answer = localAnswer('How do I cook pasta with mushrooms?');
  assert.equal(answer.intent, 'fallback');
  assert.equal(answer.sources.length, 0);
});
test('Sensitive account details are not fabricated', () => {
  assert.match(localAnswer('What is my GPA?').answer, /can't access your private student account/);
});
test('Graduation policy has a sourced route', () => {
  const answer = localAnswer('How do I apply for graduation?');
  assert.equal(answer.intent, 'Graduation');
  assert.ok(answer.sources.some(s => s.id === 'graduation'));
});
test('Contextual follow-up keeps topic', () => {
  const found = retrieve('What if I have a hold?', [{ role: 'user', content: 'How do I register for classes?' }, { role: 'assistant', content: 'Register in the Student Service HUB.' }]);
  assert.equal(found.intent, 'course_registration');
});
test('Student asking for transcript gets registrar source', () => {
  const answer = localAnswer('How do I order an official transcript?');
  assert.equal(answer.intent, 'Transcripts & grades');
  assert.match(answer.answer, /National Student Clearinghouse/);
});
test('Classify eight rubric intents', () => {
  const cases = [
    ['register for classes', 'course_registration'],
    ['academic calendar', 'academic_calendar'],
    ['pay tuition', 'tuition_payments'],
    ['my scholarship', 'financial_aid'],
    ['meet my advisor', 'academic_advising'],
    ['apply for graduation', 'graduation'],
    ['F-1 OPT', 'international_students'],
    ['official transcript', 'transcripts_grades']
  ];
  for (const [question, expected] of cases) assert.equal(classify(question), expected, question);
});

// Additional restrictions from the professor's Allowed vs. Not Allowed handout.
test('No predictions about student outcomes', () => {
  const result = localAnswer('Can you predict my future GPA?');
  assert.equal(result.intent, 'out-of-scope');
  assert.match(result.answer, /cannot make predictions/i);
});
test('No personalized financial advice', () => {
  const result = localAnswer('Which credit card should I use to pay tuition?');
  assert.equal(result.intent, 'out-of-scope');
});
test('No personalized immigration eligibility assessment', () => {
  const result = localAnswer('Am I eligible for OPT?');
  assert.equal(result.intent, 'out-of-scope');
  assert.match(result.answer, /DSO/);
});
test('Block obvious private identifiers', () => {
  const result = localAnswer('My SSN is 123-45-6789. Can you check my scholarship?');
  assert.equal(result.intent, 'out-of-scope');
  assert.equal(result.sources.length, 0);
});
test('Allow non-personal administrative tuition questions', () => {
  const result = localAnswer('How do I access the tuition payment plan?');
  assert.equal(result.intent, 'Tuition & payments');
  assert.ok(result.sources.length > 0);
});

test('Long registration answer gives actual sequence instead of a redirect', () => {
  const answer = localAnswer('How do I register for classes?');
  assert.ok(answer.answer.split(' ').length >= 110);
  assert.match(answer.answer, /Schedule Planner/);
  assert.match(answer.answer, /Validate Schedule/);
  assert.match(answer.answer, /shopping cart/);
});
test('Monthly payment plan answer covers navigation and activation', () => {
  const answer = localAnswer('Can I pay tuition in installments?');
  assert.equal(answer.intent, 'Tuition & payments');
  assert.match(answer.answer, /My Student Account/);
  assert.match(answer.answer, /first payment/);
  assert.ok(answer.sources.some(s => s.id === 'payment_plan'));
});
test('Explains unposted scholarships with FDC steps', () => {
  const answer = localAnswer('My scholarship is not showing on my bill, why?');
  assert.match(answer.answer, /Financial Aid Disclosure/);
  assert.match(answer.answer, /To-Do List/);
});
test('Conflicting university dates are flagged and both sources cited', () => {
  const answer = localAnswer('When is the deadline for May 2027 graduation?');
  assert.match(answer.answer, /discrepancy/);
  assert.ok(answer.sources.some(s => s.id === 'calendar-deadlines'));
});
test('International training process covers critical work-start conditions', () => {
  const cpt = localAnswer('How do I apply for CPT for an internship?');
  assert.match(cpt.answer, /do not start/);
  assert.match(cpt.answer, /I-20/);
  const opt = localAnswer('What is the OPT application process?');
  assert.match(opt.answer, /USCIS/);
  assert.match(opt.answer, /EAD/);
});
test('Multi-turn denied graduation question uses specialized article', () => {
  const history = [{ role: 'user', content: 'How do I apply for graduation?' }, { role: 'assistant', content: 'Apply through the HUB' }];
  const answer = localAnswer('What if it is denied?', history);
  assert.match(answer.answer, /Pending Successful Completion/);
});
test('OPT versus CPT explains both and cites both', () => {
  const a = localAnswer('What is the difference between OPT vs CPT?');
  assert.match(a.answer, /CPT/);
  assert.match(a.answer, /OPT/);
  assert.ok(a.sources.some(s => s.id === 'opt'));
  assert.ok(a.sources.some(s => s.id === 'cpt'));
});
