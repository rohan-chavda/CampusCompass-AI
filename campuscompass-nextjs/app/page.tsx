import CampusApp from '@/components/CampusApp';
import calendar from '@/data/campus-dates.json';
import directory from '@/data/campus-directory.json';
import knowledge from '@/data/knowledge.json';
import nyitGuides from '@/data/nyit-guides.json';
import studentGuides from '@/data/student-guides.json';
import type { Guide } from '@/lib/guides';

// Built on the server so the browser gets only titles and questions, not the whole knowledge base.
const guides: Guide[] = [...nyitGuides, ...directory, ...knowledge, ...studentGuides]
  .filter(doc => doc.questions.length > 0)
  .map(doc => ({ id: doc.id, title: doc.title, questions: doc.questions, keywords: doc.keywords.join(' ') }));

export default function HomePage() { return <CampusApp guides={guides} calendar={calendar} />; }
