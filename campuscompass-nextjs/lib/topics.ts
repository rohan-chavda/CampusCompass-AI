export type TopicGroup = 'academics' | 'finance' | 'support';
export type Topic = {
  id: string;
  title: string;
  question: string;
  summary: string;
  group: TopicGroup;
  icon: string;
  color: string;
  kicker: string;
  searchTerms: string;
};

export const TOPICS: Topic[] = [
  { id: 'registration', title: 'Course registration', question: 'How do I register for classes?', summary: 'Enrollment, course holds, and registration steps.', group: 'academics', icon: 'registration', color: 'purple', kicker: 'ACADEMICS', searchTerms: 'class course registration enrollment holds' },
  { id: 'calendar', title: 'Academic calendar', question: 'What are the key academic dates?', summary: 'Important dates and academic schedules.', group: 'academics', icon: 'calendar', color: 'blue', kicker: 'ACADEMICS', searchTerms: 'semester term finals exam deadlines schedules' },
  { id: 'tuition', title: 'Tuition & payments', question: 'How can I pay my tuition?', summary: 'Paying bills, plans, and account resources.', group: 'finance', icon: 'wallet', color: 'orange', kicker: 'PAYMENTS & AID', searchTerms: 'billing cost pay payment plan invoice' },
  { id: 'aid', title: 'Financial aid', question: 'Where can I check financial aid?', summary: 'Find scholarships and financial aid resources.', group: 'finance', icon: 'award', color: 'green', kicker: 'PAYMENTS & AID', searchTerms: 'scholarship grant award FAFSA' },
  { id: 'advising', title: 'Academic advising', question: 'How do I find my academic advisor?', summary: 'Find guidance and connect with an advisor.', group: 'support', icon: 'users', color: 'teal', kicker: 'STUDENT SUPPORT', searchTerms: 'academic adviser appointment counseling hold' },
  { id: 'graduation', title: 'Graduation', question: 'How do I apply for graduation?', summary: 'Graduation applications and requirements.', group: 'academics', icon: 'graduation', color: 'pink', kicker: 'ACADEMICS', searchTerms: 'graduate commencement degree diploma' },
  { id: 'international', title: 'International students', question: 'What support is available for international students?', summary: 'Where to find general OPT, CPT, and I-20 help.', group: 'support', icon: 'globe', color: 'yellow', kicker: 'STUDENT SUPPORT', searchTerms: 'visa international OIE DSO F-1 CPT OPT I-20' },
  { id: 'transcripts', title: 'Transcripts & grades', question: 'How do I order my official transcript?', summary: 'Official documents and academic records.', group: 'academics', icon: 'file', color: 'indigo', kicker: 'ACADEMICS', searchTerms: 'records registrar transcripts grades GPA' },
  { id: 'study', title: 'Study & research skills', question: 'How does active recall and spaced repetition work?', summary: 'Learn effective study habits, writing, and research.', group: 'academics', icon: 'book', color: 'purple', kicker: 'STUDENT SUCCESS', searchTerms: 'study plan active recall citations academic writing research notes' },
  { id: 'career', title: 'Career readiness', question: 'How should I prepare for an internship interview?', summary: 'Resumes, interviews, and networking skills.', group: 'support', icon: 'award', color: 'blue', kicker: 'STUDENT SUCCESS', searchTerms: 'resume internship interview networking career fair job search' },
];
export const SUGGESTED_QUESTIONS = [
  'What is the difference between graduation and commencement?',
  'Where can I find my academic advisor?',
  'How do I get my official transcript?',
  'Can I pay tuition in installments?',
  'How can international students get general CPT information?',
  'When do Spring 2027 classes start?',
  'How does active recall work?',
  'How do I improve my internship resume?',
  'How do I reset my NYIT password?',
  'Where can I talk to a counselor?',
  'Can I take a class at another college?',
];
