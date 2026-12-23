export type Guide = { id: string; title: string; questions: string[]; keywords: string };
export type CampusDate = { date: string; title: string; question: string };
export type CampusNotice = { from: string; to: string; text: string; question: string };
export type CampusCalendar = { source: string; reviewed: string; notices: CampusNotice[]; dates: CampusDate[] };

/** Today's date in New York as YYYY-MM-DD, so date comparisons match the university calendar. */
export function newYorkToday(now = new Date()): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' }).format(now);
}

export function upcomingDates(calendar: CampusCalendar, today: string, limit = 4): CampusDate[] {
  return calendar.dates.filter(item => item.date >= today).slice(0, limit);
}

export function activeNotice(calendar: CampusCalendar, today: string): CampusNotice | null {
  return calendar.notices.find(notice => notice.from <= today && today <= notice.to) ?? null;
}

/** Rank guides for the search box: every word must match, and title or question matches come first. */
export function searchGuides(guides: Guide[], text: string, limit = 8): { guide: Guide; question: string }[] {
  const words = text.toLowerCase().split(/[^a-z0-9-]+/).filter(Boolean);
  if (!words.length) return [];
  return guides
    .map(guide => {
      const title = guide.title.toLowerCase();
      const questions = guide.questions.map(q => q.toLowerCase());
      const all = [title, ...questions, guide.keywords.toLowerCase()].join(' ');
      if (!words.every(word => all.includes(word))) return null;
      const best = questions.map(q => words.filter(word => q.includes(word)).length);
      const index = best.indexOf(Math.max(...best));
      const score = words.filter(word => title.includes(word)).length * 2 + best[index];
      return { guide, question: guide.questions[index], score };
    })
    .filter(item => item !== null)
    .sort((a, b) => b.score - a.score)
    .slice(0, limit);
}
