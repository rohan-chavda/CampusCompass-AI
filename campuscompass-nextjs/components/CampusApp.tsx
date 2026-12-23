'use client';

import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent, type ChangeEvent } from 'react';
import Icon from './Icon';
import { SCENARIOS, SUGGESTED_QUESTIONS, TOPICS, type Topic, type TopicGroup } from '@/lib/topics';
import { activeNotice, newYorkToday, searchGuides, upcomingDates, type CampusCalendar, type Guide } from '@/lib/guides';

type UiMessage = {
  id: number;
  role: 'user' | 'assistant';
  content: string;
  time: string;
  mode?: 'knowledge-only' | 'ai-rag' | 'general' | 'ai-general';
  topicId?: string;
  sources?: { id: string; title: string; url: string; updated?: string }[];
  followUps?: string[];
  notice?: string;
};
type ChatReply = { answer: string; topicId?: string | null; mode: NonNullable<UiMessage['mode']>; sources: NonNullable<UiMessage['sources']>; followUps: string[]; notice?: string };
const PROVIDER_NAMES: Record<string, string> = { gemini: 'Google Gemini', groq: 'Groq', ollama: 'Ollama on this computer', openai: 'OpenAI' };
const providerName = (p?: string | null) => (p && PROVIDER_NAMES[p]) || 'the AI model';
type KnowledgeStats = { articles?: number; officeCards?: number; manualSections?: number; intents?: number; model?: string | null; provider?: string | null };
type Filter = 'all' | TopicGroup;
type DialogName = 'search' | 'knowledge' | 'about' | null;
type Status = 'checking' | 'waking' | 'knowledge-only' | 'ai-rag' | 'unavailable';
const sourceHome = 'https://www.nyit.edu/students/student-service-hub/';
const safeSourceUrl = (url: string) => { try { return new URL(url).protocol === 'https:'; } catch { return false; } };
const isUniversitySource = (url: string) => { try { const host = new URL(url).hostname; return host === 'nyit.edu' || host.endsWith('.nyit.edu'); } catch { return false; } };

function formatDate(iso: string, withYear = false) {
  return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', ...(withYear ? { year: 'numeric' } : {}), timeZone: 'UTC' }).format(new Date(`${iso}T00:00:00Z`));
}
function formatTime() {
  return new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }).format(new Date());
}
// Phone numbers, email addresses and nyit.edu addresses in answers become links; everything else stays plain text.
const LINKABLE = /([A-Za-z0-9._-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}|\b\d{3}[.-]\d{3}[.-]\d{4}\b|\b(?:[a-z0-9-]+\.)*nyit\.edu(?:\/[A-Za-z0-9/_-]+)?)/g;
function linkFor(text: string) {
  if (text.includes('@')) return `mailto:${text}`;
  if (/^\d/.test(text)) return `tel:+1${text.replace(/\D/g, '')}`;
  return `https://${text}`;
}
function renderLinks(text: string) {
  return text.split(LINKABLE).map((part, i) => {
    if (i % 2 === 0) return part;
    const href = linkFor(part);
    return href.startsWith('https:')
      ? <a key={i} href={href} target="_blank" rel="noopener noreferrer">{part}</a>
      : <a key={i} href={href}>{part}</a>;
  });
}
function renderInline(text: string) {
  // Whitelisted markdown-lite rendering; never interpret generated HTML.
  return text.split(/(\*\*[^*]+\*\*|\*[^*\s](?:[^*]*[^*\s])?\*)/g).map((part, i) => {
    if (part.length > 4 && part.startsWith('**') && part.endsWith('**')) return <strong key={i}>{renderLinks(part.slice(2, -2))}</strong>;
    if (part.length > 2 && part.startsWith('*') && part.endsWith('*')) return <em key={i}>{renderLinks(part.slice(1, -1))}</em>;
    return <span key={i}>{renderLinks(part)}</span>;
  });
}
const BULLET = /^[-*•]\s+/;
const NUMBERED = /^\d{1,2}[.)]\s+/;
const lineKind = (line: string) => BULLET.test(line) ? 'ul' : NUMBERED.test(line) ? 'ol' : 'p';
function CopyableText({ content }: { content: string }) {
  const blocks = content.trim().split(/\n\s*\n+/);
  return <div className="message-copy">{blocks.map((block, i) => {
    const lines = block.split('\n').map(line => line.trim()).filter(Boolean);
    if (!lines.length) return null;
    const heading = /^\*\*([^*]+)\*\*$/.exec(lines[0]);
    // A list can follow a sentence without a blank line, so group neighbouring lines of the same kind.
    const groups: { kind: 'ul' | 'ol' | 'p'; lines: string[] }[] = [];
    for (const line of heading ? lines.slice(1) : lines) {
      const kind = lineKind(line);
      if (groups.at(-1)?.kind === kind) groups.at(-1)!.lines.push(line);
      else groups.push({ kind, lines: [line] });
    }
    return <div key={i} className="answer-section">
      {heading && <h4 className="message-section-title">{heading[1]}</h4>}
      {groups.map((group, g) => {
        if (group.kind === 'ul') return <ul key={g} className="answer-steps">{group.lines.map((line, j) => <li key={j}>{renderInline(line.replace(BULLET, ''))}</li>)}</ul>;
        if (group.kind === 'ol') return <ol key={g} className="answer-steps" start={parseInt(group.lines[0], 10)}>{group.lines.map((line, j) => <li key={j}>{renderInline(line.replace(NUMBERED, ''))}</li>)}</ol>;
        return <p key={g}>{group.lines.map((line, j) => <span key={j}>{j > 0 && ' '}{renderInline(line)}</span>)}</p>;
      })}
    </div>;
  })}</div>;
}
function SourcePanel({ sources }: { sources: NonNullable<UiMessage['sources']> }) {
  const [expanded, setExpanded] = useState(false);
  const trustedSources = sources.filter(source => safeSourceUrl(source.url));
  if (!trustedSources.length) return null;
  const reviewed = trustedSources.map(source => source.updated).filter(Boolean).sort().at(-1);
  return <div className="sources">
    <button type="button" className="sources-toggle" aria-expanded={expanded} onClick={() => setExpanded(value => !value)}>
      <span><Icon name="shield" /> {trustedSources.length === 1 ? '1 source' : `${trustedSources.length} sources`}{reviewed && <span className="source-optional">reviewed {formatDate(reviewed, true)}</span>}</span>
      <Icon name="chevron" />
    </button>
    {expanded && <div className="sources-list">{trustedSources.map(source => <a key={source.url} className="source-link" href={source.url} target="_blank" rel="noopener noreferrer"><span>{sources.indexOf(source) + 1}. {source.title}<small>{new URL(source.url).hostname}{!isUniversitySource(source.url) && ' · general reference'}</small></span><Icon name="arrow-up"/></a>)}<p className="sources-caption">Written by CampusCompass from these pages. For decisions about your own record, the office has the final word.</p></div>}
  </div>;
}
function MessageBubble({ message, onFollowUp, onToast }: { message: UiMessage; onFollowUp: (s: string) => void; onToast: (s: string) => void }) {
  const [helpful, setHelpful] = useState(false);
  const [copied, setCopied] = useState(false);
  const isUser = message.role === 'user';
  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      onToast('Answer copied to clipboard');
      window.setTimeout(() => setCopied(false), 1800);
    } catch { onToast('Clipboard unavailable in this browser'); }
  };
  return <div className={`message-group ${isUser ? 'user-group' : 'bot-group'}`}>
    {!isUser && <span className="message-avatar"><Icon name="compass" /></span>}
    <div className="message-body">
      {!isUser && <div className="message-author">CampusCompass <span className="bot-label">{message.mode === 'ai-general' || message.mode === 'general' ? 'General knowledge' : message.sources?.length ? 'From official sources' : 'Assistant'}</span></div>}
      <div className={isUser ? 'user-bubble' : 'bot-bubble'}><CopyableText content={message.content}/></div>
      <div className="message-meta"><span className="message-time">{message.time}</span>
        {!isUser && <>
          <button className={`message-action ${copied ? 'is-active' : ''}`} type="button" onClick={handleCopy} aria-label="Copy answer"><Icon name={copied ? 'check' : 'copy'}/>{copied ? ' Copied' : ' Copy'}</button>
          <button className={`message-action ${helpful ? 'is-active' : ''}`} type="button" aria-pressed={helpful} onClick={() => { setHelpful(!helpful); if (!helpful) onToast('Thanks! Feedback stays in this session.'); }}><Icon name={helpful ? 'check' : 'smile'}/>{helpful ? ' Thanks!' : ' Helpful'}</button>
        </>}
      </div>
      {!isUser && !!message.sources?.length && <SourcePanel sources={message.sources} />}
      {!isUser && !!message.followUps?.length && <div className="followups">{message.followUps.slice(0,3).map(followUp => <button key={followUp} type="button" className="followup-chip" onClick={() => onFollowUp(followUp)}>{followUp}</button>)}</div>}
    </div>
  </div>;
}
function TypingIndicator() {
  return <div className="message-group bot-group" id="typingIndicator"><div className="message-avatar"><Icon name="compass" /></div><div className="message-body"><div className="message-author">CampusCompass <span className="bot-label">Looking that up</span></div><div className="bot-bubble typing-bubble"><span/><span/><span/></div></div></div>;
}
export default function CampusApp({ guides, calendar }: { guides: Guide[]; calendar: CampusCalendar }) {
  const [messages, setMessages] = useState<UiMessage[]>([]);
  const [draft, setDraft] = useState('');
  const [answerStyle, setAnswerStyle] = useState<'detailed' | 'concise' | 'checklist'>('detailed');
  const [busy, setBusy] = useState(false);
  const [topicFilter, setTopicFilter] = useState<Filter>('all');
  const [selectedTopic, setSelectedTopic] = useState<string | null>(null);
  const [theme, setTheme] = useState<'light' | 'dark'>('light');
  const [status, setStatus] = useState<Status>('checking');
  const [stats, setStats] = useState<KnowledgeStats>({});
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [dialog, setDialog] = useState<DialogName>(null);
  const [searchText, setSearchText] = useState('');
  const [today, setToday] = useState<string | null>(null); // set in the browser so the page never shows a stale build date
  const [toast, setToast] = useState('');
  const [showScroll, setShowScroll] = useState(false);
  const scrollRef = useRef<HTMLElement>(null);
  const composerRef = useRef<HTMLTextAreaElement>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const controllerRef = useRef<AbortController | null>(null);
  const requestIdRef = useRef(0);
  const messageIdRef = useRef(0);
  const suggestionIndexRef = useRef(-1);
  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const visibleTopics = useMemo(() => TOPICS.filter(topic => topicFilter === 'all' || topic.group === topicFilter), [topicFilter]);
  const searchResults = useMemo(() => searchText.trim()
    ? searchGuides(guides, searchText).map(({ guide, question }) => ({ id: guide.id, title: question, detail: guide.title, question, icon: 'book' }))
    : TOPICS.map(topic => ({ id: topic.id, title: topic.title, detail: topic.summary, question: topic.question, icon: topic.icon })), [guides, searchText]);
  const notice = today ? activeNotice(calendar, today) : null;
  const dates = today ? upcomingDates(calendar, today) : [];

  const showToast = useCallback((text: string) => {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    setToast(text);
    toastTimerRef.current = setTimeout(() => setToast(''), 2800);
  }, []);
  const focusComposer = useCallback(() => composerRef.current?.focus(), []);
  const scrollBottom = useCallback(() => {
    requestAnimationFrame(() => { const scroller = scrollRef.current; if (scroller) { scroller.scrollTop = scroller.scrollHeight; setShowScroll(false); } });
  }, []);
  const closeDialog = useCallback(() => { dialogRef.current?.close(); setDialog(null); }, []);
  const reset = useCallback(() => {
    requestIdRef.current += 1;
    controllerRef.current?.abort(); controllerRef.current = null;
    setBusy(false); setMessages([]); setDraft(''); setSelectedTopic(null); setTopicFilter('all'); setSidebarOpen(false); setDialog(null);
    scrollRef.current?.scrollTo({ top: 0, behavior: 'auto' });
    requestAnimationFrame(() => composerRef.current?.focus());
  }, []);
  const stopResponse = useCallback(() => {
    requestIdRef.current += 1;
    controllerRef.current?.abort(); controllerRef.current = null;
    setBusy(false); showToast('Response stopped. You can ask another question.');
  }, [showToast]);
  const sendMessage = useCallback(async (value?: string) => {
    const question = String(value ?? draft).trim();
    if (busy || !question) return;
    if (question.length > 1000) { showToast('Questions are limited to 1000 characters.'); return; }
    closeDialog(); setSidebarOpen(false);
    const previous = messages.slice(-8).map(({ role, content, topicId }) => ({ role, content, topicId }));
    const id = ++requestIdRef.current;
    const userMessage: UiMessage = { id: ++messageIdRef.current, role: 'user', content: question, time: formatTime() };
    setMessages(current => [...current, userMessage]);
    setSelectedTopic(TOPICS.find(topic => topic.question === question)?.id ?? null);
    setDraft(''); setBusy(true);
    const controller = new AbortController(); controllerRef.current = controller;
    try {
      const response = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: question, history: previous, style: answerStyle }), signal: controller.signal });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || 'The request could not be completed.');
      if (id !== requestIdRef.current) return;
      const reply = payload as ChatReply;
      setMessages(current => [...current, { id: ++messageIdRef.current, role: 'assistant', content: reply.answer, topicId: reply.topicId ?? undefined, sources: reply.sources || [], followUps: reply.followUps || [], notice: reply.notice, mode: reply.mode, time: formatTime() }]);
    } catch (error) {
      if (id !== requestIdRef.current || (error instanceof Error && error.name === 'AbortError')) return;
      setMessages(current => [...current, { id: ++messageIdRef.current, role: 'assistant', content: `I couldn't reach the assistant. ${error instanceof Error ? error.message : 'Please try again.'} Please try again in a moment, or contact the Enrollment Services Center at askesc@nyit.edu.`, time: formatTime(), mode: 'knowledge-only' }]);
    } finally {
      if (id === requestIdRef.current) { setBusy(false); controllerRef.current = null; }
    }
  }, [busy, closeDialog, draft, messages, showToast, answerStyle]);
  const toggleTheme = useCallback(() => setTheme(value => {
    const next = value === 'dark' ? 'light' : 'dark';
    try { window.localStorage.setItem('campuscompass-theme', next); } catch { /* preference optional */ }
    return next;
  }), []);
  const openSearch = useCallback(() => { setSearchText(''); setSidebarOpen(false); setDialog('search'); }, []);

  useEffect(() => { setToday(newYorkToday()); }, []);
  useEffect(() => { try { if (localStorage.getItem('campuscompass-theme') === 'dark') setTheme('dark'); } catch { /* optional */ } }, []);
  useEffect(() => { document.body.dataset.theme = theme; document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'dark' ? '#0c1628' : '#0b2347'); }, [theme]);
  // A free host puts the Python API to sleep when idle; it takes about a minute to wake, so keep checking for ~2 minutes.
  useEffect(() => {
    let cancelled = false; let timer: ReturnType<typeof setTimeout> | undefined;
    const check = (attempt: number) => fetch('/api/health', { cache: 'no-store' }).then(r => r.json()).catch(() => ({})).then(data => {
      if (cancelled) return;
      if (data.mode === 'ai-rag' || data.mode === 'knowledge-only') { setStatus(data.mode); setStats(data); return; }
      if (attempt >= 15) { setStatus('unavailable'); return; }
      setStatus('waking'); timer = setTimeout(() => check(attempt + 1), 8000);
    });
    check(1);
    return () => { cancelled = true; if (timer) clearTimeout(timer); };
  }, []);
  // While waiting, show the newest message; when an answer arrives, start reading from the question, not the end.
  useEffect(() => {
    if (!messages.length) return;
    if (messages.at(-1)?.role === 'user') { scrollBottom(); return; }
    requestAnimationFrame(() => {
      const area = scrollRef.current;
      const question = area?.querySelector<HTMLElement>('.message-group.user-group:nth-last-child(2)');
      if (area && question) area.scrollTo({ top: area.scrollTop + question.getBoundingClientRect().top - area.getBoundingClientRect().top - 24 });
      updateScrollButton();
    });
  }, [messages, scrollBottom]);
  useEffect(() => { if (composerRef.current) { composerRef.current.style.height = 'auto'; composerRef.current.style.height = `${Math.min(composerRef.current.scrollHeight,130)}px`; } }, [draft]);
  useEffect(() => {
    const modal = dialogRef.current;
    if (dialog && modal && !modal.open) modal.showModal();
    if (!dialog && modal?.open) modal.close();
    if (dialog === 'search') requestAnimationFrame(() => searchRef.current?.focus());
  }, [dialog]);
  useEffect(() => {
    function keyListener(event: globalThis.KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); if (dialog === 'search') closeDialog(); else openSearch(); }
      if (event.key === 'Escape') setSidebarOpen(false);
    }
    document.addEventListener('keydown', keyListener);
    return () => document.removeEventListener('keydown', keyListener);
  }, [dialog, closeDialog, openSearch]);
  useEffect(() => () => { controllerRef.current?.abort(); if (toastTimerRef.current) clearTimeout(toastTimerRef.current); }, []);

  function updateScrollButton() {
    const area = scrollRef.current;
    setShowScroll(!!area && area.scrollHeight - area.scrollTop - area.clientHeight > 180);
  }
  function composerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); if (!busy) void sendMessage(); }
  }
  function changeComposer(event: ChangeEvent<HTMLTextAreaElement>) { setDraft(event.target.value); }
  function suggest() {
    suggestionIndexRef.current = (suggestionIndexRef.current + 1) % SUGGESTED_QUESTIONS.length;
    setDraft(SUGGESTED_QUESTIONS[suggestionIndexRef.current]); showToast('Question added to your message box'); focusComposer();
  }
  function askTopic(topic: Topic) { void sendMessage(topic.question); }
  function openInfo(name: 'knowledge' | 'about') { setSidebarOpen(false); setDialog(name); }

  const guideCount = stats.articles !== undefined && stats.officeCards !== undefined ? stats.articles + stats.officeCards : guides.length;
  const statusText = status === 'ai-rag' || status === 'knowledge-only' ? 'Ready' : status === 'unavailable' ? 'Offline' : status === 'waking' ? 'Starting up, about a minute' : 'Connecting';

  return <div className="app-shell">
    {sidebarOpen && <div className="sidebar-scrim" onClick={() => setSidebarOpen(false)} role="presentation"/>}
    <aside className={`sidebar ${sidebarOpen ? 'expanded' : ''}`} aria-label="Main navigation">
      <div className="brand-row">
        <span className="brand-mark"><Icon name="compass"/></span>
        <span className="brand-copy"><strong>CampusCompass</strong><small>Student services assistant</small></span>
        <button type="button" className="sidebar-close icon-button" aria-label="Close navigation" onClick={() => setSidebarOpen(false)}><Icon name="x"/></button>
      </div>
      <button type="button" className="new-chat" onClick={reset}><Icon name="plus"/> New conversation</button>
      <nav className="topic-list" aria-label="Student services topics">
        {TOPICS.map(topic => <button key={topic.id} type="button" className={`topic ${selectedTopic === topic.id ? 'selected' : ''}`} onClick={() => askTopic(topic)}><Icon name={topic.icon}/> {topic.title}</button>)}
      </nav>
      <div className="sidebar-help">
        <strong>Need help right now?</strong>
        <p>Emergency: <a href="tel:911">911</a><br/>Crisis support, 24/7: call or text <a href="tel:988">988</a><br/>Campus Security: <a href="tel:+15166867789">516.686.7789</a></p>
      </div>
      <button type="button" className="sidebar-about" onClick={() => openInfo('knowledge')}><Icon name="book"/> How answers are sourced</button>
      <p className="sidebar-footer">Student-built prototype for BUSA 730. Not an official New York Tech service.</p>
    </aside>

    <main className="main-panel">
      <header className="topbar">
        <button className="icon-button mobile-menu" aria-label="Open navigation" aria-expanded={sidebarOpen} type="button" onClick={() => setSidebarOpen(v => !v)}><Icon name="menu"/></button>
        <button className="command-button" type="button" onClick={openSearch}><Icon name="search"/><span>Search {guideCount} guides</span><kbd>Ctrl K</kbd></button>
        <div className="topbar-right">
          <span className={`status-badge ${status === 'unavailable' ? 'is-offline' : status === 'ai-rag' || status === 'knowledge-only' ? '' : 'is-pending'}`}>{statusText}</span>
          <button className="icon-button" type="button" onClick={toggleTheme} aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}><Icon name={theme === 'dark' ? 'sun' : 'moon'}/></button>
          <button className="icon-button" type="button" aria-label="About CampusCompass" onClick={() => openInfo('about')}><Icon name="info"/></button>
        </div>
      </header>
      {notice && <div className="campus-notice" role="status"><Icon name="calendar"/><span>{notice.text}</span><button type="button" onClick={() => void sendMessage(notice.question)}>Details</button></div>}
      <section className="chat-space" ref={scrollRef} aria-label="Chat conversation" onScroll={updateScrollButton}>
        {messages.length === 0 ? <div className="welcome">
          <section className="hero" aria-labelledby="heroTitle">
            <div className="hero-content">
              <h1 id="heroTitle">Ask anything about New York Tech.</h1>
              <p>Registration, tuition, aid, visas, housing, a lost ID. You get a clear answer, the right office, and the official page behind it.</p>
              <div className="hero-actions">
                <button className="hero-primary" type="button" onClick={focusComposer}>Ask a question</button>
                <button className="hero-secondary" type="button" onClick={suggest}>Suggest one for me</button>
              </div>
            </div>
            <div className="hero-dates">
              <h2>Coming up</h2>
              <ul>{dates.map(item => <li key={item.date}><button type="button" onClick={() => void sendMessage(item.question)}><time dateTime={item.date}>{formatDate(item.date)}</time><span>{item.title}</span></button></li>)}</ul>
            </div>
          </section>
          <section className="discover" id="discover" aria-labelledby="discoverTitle">
            <div className="discover-heading">
              <h2 id="discoverTitle">Browse by topic</h2>
              <div className="filters" aria-label="Filter topics">{([['all','All'],['academics','Academics'],['finance','Payments and aid'],['support','Student support']] as [Filter,string][]).map(([key,label]) => <button key={key} className={`filter-chip ${topicFilter === key ? 'active' : ''}`} aria-pressed={topicFilter === key} type="button" onClick={() => setTopicFilter(key)}>{label}</button>)}</div>
            </div>
            <div className="cards-grid">{visibleTopics.map(topic => <button key={topic.id} className="service-card" type="button" onClick={() => askTopic(topic)}><Icon name={topic.icon}/><strong>{topic.title}</strong><span>{topic.summary}</span></button>)}</div>
          </section>
          <section className="scenarios" aria-labelledby="scenariosTitle">
            <h2 id="scenariosTitle">When it’s more complicated</h2>
            <div className="scenarios-grid">{SCENARIOS.map(item => <button key={item.title} type="button" onClick={() => void sendMessage(item.question)}><span>{item.title}</span><Icon name="arrow"/></button>)}</div>
          </section>
        </div> : <div className="conversation"><div className="messages" aria-live="polite" aria-relevant="additions">{messages.map(message => <MessageBubble key={message.id} message={message} onFollowUp={question => void sendMessage(question)} onToast={showToast}/>)}{busy && <TypingIndicator/>}</div></div>}
      </section>
      {showScroll && messages.length > 0 && <button className="scroll-down" type="button" aria-label="Scroll to latest message" onClick={scrollBottom}><Icon name="down"/></button>}
      <div className="composer-wrap">
        <div className="composer-container">
          <div className="composer">
            <label className="visually-hidden" htmlFor="question">Ask about university student services</label>
            <textarea ref={composerRef} id="question" placeholder="Ask about classes, bills, visas, campus life..." rows={1} maxLength={1000} value={draft} onChange={changeComposer} onKeyDown={composerKeyDown}/>
            <button className="send-btn" type="button" aria-label={busy ? 'Stop generating response' : 'Send message'} title={busy ? 'Stop response' : 'Send message'} disabled={!busy && !draft.trim()} onClick={() => busy ? stopResponse() : void sendMessage()}><Icon name={busy ? 'stop' : 'arrow'}/></button>
          </div>
          <div className="composer-bottom">
            <div className="answer-style-switch" role="group" aria-label="Answer length">{([['detailed','Full answer'],['concise','Short'],['checklist','Checklist']] as const).map(([value,label]) => <button type="button" key={value} className={answerStyle === value ? 'active' : ''} aria-pressed={answerStyle === value} onClick={() => setAnswerStyle(value)}>{label}</button>)}</div>
            <span>{draft.length > 800 ? `${draft.length} / 1000` : status === 'ai-rag' ? `Answers are written with ${providerName(stats.provider)}. Don’t share ID numbers or passwords.` : 'Don’t share ID numbers, passwords or card details.'}</span>
          </div>
        </div>
      </div>
    </main>

    <dialog key={dialog ?? 'closed'} className={`modal ${dialog === 'search' ? 'search-modal' : 'info-modal'}`} ref={dialogRef} aria-label={dialog === 'search' ? 'Search guides' : dialog === 'knowledge' ? 'How answers are sourced' : 'About CampusCompass'} onClose={() => setDialog(null)} onClick={event => { if (event.target === event.currentTarget) closeDialog(); }}>
      {dialog === 'search' && <>
        <div className="search-modal-input"><Icon name="search"/><label className="visually-hidden" htmlFor="searchInput">Search guides</label><input ref={searchRef} type="search" id="searchInput" autoComplete="off" maxLength={100} placeholder="Try “parking” or “refund”" value={searchText} onChange={event => setSearchText(event.target.value)} onKeyDown={event => { if (event.key === 'Enter' && searchText.trim()) void sendMessage(searchResults[0]?.question ?? searchText); }}/><button className="keycap" type="button" onClick={closeDialog}>Esc</button></div>
        <div className="search-results">{searchResults.length ? searchResults.map(result => <button type="button" className="search-result" key={result.id} onClick={() => void sendMessage(result.question)}><Icon name={result.icon}/><span><strong>{result.title}</strong><small>{result.detail}</small></span></button>) : <div className="search-empty">No guide matches that yet.<button type="button" onClick={() => void sendMessage(searchText)}>Ask CampusCompass anyway</button></div>}</div>
      </>}
      {dialog === 'knowledge' && <>
        <div className="modal-header"><h2>How answers are sourced</h2><button type="button" className="icon-button" aria-label="Close" onClick={closeDialog}><Icon name="x"/></button></div>
        <p>CampusCompass answers New York Tech questions from {guideCount} guides and {stats.manualSections ?? 36} handbook sections. Each guide was written from an official New York Tech page and reviewed on {formatDate(calendar.reviewed, true)}.</p>
        <dl className="facts">
          <div><dt>It shows its work</dt><dd>Every New York Tech answer links to the page it came from.</dd></div>
          <div><dt>It doesn’t guess</dt><dd>If a date, fee or phone number isn’t in a source, it says so and gives you an office to contact.</dd></div>
          <div><dt>It flags conflicts</dt><dd>When two official pages disagree, you see both.</dd></div>
          <div><dt>It can’t see your records</dt><dd>Grades, balances and holds stay in the Student Service HUB.</dd></div>
        </dl>
        <a className="modal-external" href={sourceHome} target="_blank" rel="noopener noreferrer">Open the Student Service HUB <Icon name="arrow-up"/></a>
      </>}
      {dialog === 'about' && <>
        <div className="modal-header"><h2>About CampusCompass</h2><button type="button" className="icon-button" aria-label="Close" onClick={closeDialog}><Icon name="x"/></button></div>
        <p>CampusCompass is a prototype built by New York Tech students in BUSA 730, Practical AI. It brings answers from many university offices into one conversation. It is <strong>not</strong> an official New York Tech service.</p>
        <dl className="facts">
          <div><dt>Private by design</dt><dd>CampusCompass doesn’t save chats. They disappear when you close the page.{status === 'ai-rag' ? ` Questions are sent to ${providerName(stats.provider)} to write answers, with phone numbers and personal emails removed.` : ''}</dd></div>
          <div><dt>Safety first</dt><dd>If someone may be in danger, it goes straight to 988, 911 and Campus Security.</dd></div>
          <div><dt>Clear limits</dt><dd>It doesn’t give medical, legal, immigration or financial advice, or predict admission, grades or aid.</dd></div>
        </dl>
        <button className="modal-external" type="button" onClick={closeDialog}>Got it</button>
      </>}
    </dialog>
    {toast && <div className="toast" role="status">{toast}</div>}
  </div>;
}
