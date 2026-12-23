export type TopicGroup = 'academics' | 'finance' | 'support';
export type Topic = {
  id: string;
  title: string;
  question: string;
  summary: string;
  group: TopicGroup;
  icon: string;
  kicker: string;
  searchTerms: string;
};

export const TOPICS: Topic[] = [
  { id: 'registration', title: 'Course registration', question: 'How do I register for classes?', summary: 'Register, clear a hold, join a waitlist, drop or withdraw.', group: 'academics', icon: 'registration', kicker: 'Academics', searchTerms: 'class course registration enrollment holds waitlist drop' },
  { id: 'calendar', title: 'Academic calendar', question: 'What are the key academic dates?', summary: 'Semester dates, breaks, finals and deadlines.', group: 'academics', icon: 'calendar', kicker: 'Academics', searchTerms: 'semester term finals exam deadlines schedules break' },
  { id: 'tuition', title: 'Tuition & payments', question: 'How can I pay my tuition?', summary: 'Rates, due dates, payment plans and refunds.', group: 'finance', icon: 'wallet', kicker: 'Payments and aid', searchTerms: 'billing cost pay payment plan invoice refund' },
  { id: 'aid', title: 'Financial aid', question: 'Where can I check financial aid?', summary: 'FAFSA, scholarships, loans and keeping your aid.', group: 'finance', icon: 'award', kicker: 'Payments and aid', searchTerms: 'scholarship grant award FAFSA TAP loan' },
  { id: 'advising', title: 'Academic advising', question: 'How do I find my academic advisor?', summary: 'Reach an advisor, change majors, plan your degree.', group: 'support', icon: 'users', kicker: 'Student support', searchTerms: 'academic adviser appointment major minor hold' },
  { id: 'graduation', title: 'Graduation', question: 'How do I apply for graduation?', summary: 'Applications, honors, commencement and diplomas.', group: 'academics', icon: 'graduation', kicker: 'Academics', searchTerms: 'graduate commencement degree diploma honors' },
  { id: 'international', title: 'International students', question: 'What support is available for international students?', summary: 'I-20, CPT, OPT, travel signatures and F-1 rules.', group: 'support', icon: 'globe', kicker: 'Student support', searchTerms: 'visa international OIE DSO F-1 CPT OPT I-20' },
  { id: 'transcripts', title: 'Transcripts & grades', question: 'How do I order my official transcript?', summary: 'Transcripts, GPA, incompletes and grade appeals.', group: 'academics', icon: 'file', kicker: 'Academics', searchTerms: 'records registrar transcripts grades GPA' },
  { id: 'study', title: 'Tutoring & study skills', question: 'Where can I get tutoring?', summary: 'Free tutoring, writing help and better study habits.', group: 'academics', icon: 'book', kicker: 'Student success', searchTerms: 'tutor study plan active recall citations academic writing research notes library' },
  { id: 'career', title: 'Jobs & careers', question: 'Where can I get help finding an internship at NYIT?', summary: 'Internships, campus jobs, resumes and interviews.', group: 'support', icon: 'spark', kicker: 'Student success', searchTerms: 'resume internship interview networking career fair job search work-study' },
];
export const SUGGESTED_QUESTIONS = [
  'How do I set up a payment plan?',
  'Where can I talk to a counselor?',
  'Can I borrow a laptop?',
  'What GPA is Dean\'s List?',
  'How do I get a travel signature?',
  'What time is the Hicksville shuttle?',
  'How do I reset my NYIT password?',
  'Can I retake a class to improve my grade?',
  'Is there emergency financial help?',
  'How do I get my textbooks?',
  'Can I take a class at another college and transfer it?',
];
export const SCENARIOS = [
  { title: 'My scholarship is missing and I can’t register', question: 'My scholarship is not showing and I have a registration hold. What should I do?' },
  { title: 'I might fail a class. What are my options?', question: 'I\'m failing a class, what should I do?' },
  { title: 'I’m on F-1 and want to drop a class', question: 'Can I drop a class on an F-1 visa?' },
  { title: 'I can’t afford my tuition this semester', question: 'I can\'t afford my tuition' },
];
