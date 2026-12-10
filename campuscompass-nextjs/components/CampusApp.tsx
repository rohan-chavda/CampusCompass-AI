'use client';

import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent, type ChangeEvent } from 'react';
import Icon from './Icon';
import { TOPICS, SUGGESTED_QUESTIONS, type Topic, type TopicGroup } from '@/lib/topics';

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

function formatTime() {
  return new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }).format(new Date());
}
function renderBold(text: string) {
  // Whitelisted markdown-lite rendering; never interpret generated HTML.
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) => part.startsWith('**') && part.endsWith('**')
    ? <strong key={i}>{part.slice(2, -2)}</strong> : <span key={i}>{part}</span>);
}
function CopyableText({ content }: { content: string }) {
  const blocks = content.trim().split(/\n\s*\n+/);
  return <div className="message-copy">{blocks.map((block, i) => {
    const lines = block.split('\n').map(line => line.trim()).filter(Boolean);
    if (!lines.length) return null;
    const heading = /^\*\*([^*]+)\*\*$/.exec(lines[0]);
    const remaining = heading ? lines.slice(1) : lines;
    const isBulletList = remaining.length > 0 && remaining.every(line => /^[-*•]\s+/.test(line));
    return <div key={i} className="answer-section">
      {heading && <h4 className="message-section-title">{heading[1]}</h4>}
      {isBulletList ? <ul className="answer-steps">{remaining.map((line, j) => <li key={j}>{renderBold(line.replace(/^[-*•]\s+/, ''))}</li>)}</ul>
        : remaining.length > 0 && <p>{remaining.map((line, j) => <span key={j}>{j > 0 && ' '}{renderBold(line)}</span>)}</p>}
    </div>;
  })}</div>;
}
function SourcePanel({ sources }: { sources: NonNullable<UiMessage['sources']> }) {
  const [expanded, setExpanded] = useState(false);
  const trustedSources = sources.filter(source => safeSourceUrl(source.url));
  if (!trustedSources.length) return null;
  return <div className="sources">
    <button type="button" className="sources-toggle" aria-expanded={expanded} onClick={() => setExpanded(value => !value)}>
      <span><Icon name="shield" /> Verify sources <span className="source-optional">· optional</span></span>
      <span>{trustedSources.length} source{trustedSources.length === 1 ? '' : 's'} <Icon name="chevron" /></span>
    </button>
    {expanded && <div className="sources-list"><div className="sources-caption">This is a CampusCompass explanation based on public university references, not an official policy decision. Non-NYIT links are general study or career references, not university policy. Reviewed December 2026.</div>{trustedSources.map(source => <a key={source.id} className="source-link" href={source.url} target="_blank" rel="noopener noreferrer"><Icon name="book"/><span>{source.title}{!isUniversitySource(source.url) && <small> · general reference</small>}</span><Icon name="arrow-up"/></a>)}</div>}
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
      {!isUser && <div className="message-author">CampusCompass <span className="bot-label">{message.mode === 'ai-rag' ? 'AI + Sources' : message.mode === 'ai-general' ? 'AI · General knowledge' : message.mode === 'general' ? 'General knowledge' : 'Source-backed'}</span></div>}
      <div className={isUser ? 'user-bubble' : 'bot-bubble'}><CopyableText content={message.content}/></div>
      <div className="message-meta"><span className="message-time">{message.time}</span>
        {!isUser && <>
          <button className={`message-action ${copied ? 'is-active' : ''}`} type="button" onClick={handleCopy} aria-label="Copy answer"><Icon name={copied ? 'check' : 'copy'}/>{copied ? ' Copied' : ' Copy'}</button>
          <button className={`message-action ${helpful ? 'is-active' : ''}`} type="button" aria-pressed={helpful} onClick={() => { setHelpful(!helpful); if (!helpful) onToast('Thanks! Feedback stays in this session.'); }}><Icon name={helpful ? 'check' : 'smile'}/>{helpful ? ' Thanks!' : ' Helpful'}</button>
        </>}
      </div>
      {!isUser && !!message.sources?.length && <SourcePanel sources={message.sources} />}
      {!isUser && !!message.notice && <div className="notice">{message.notice}</div>}
      {!isUser && !!message.followUps?.length && <div className="followups">{message.followUps.slice(0,3).map(followUp => <button key={followUp} type="button" className="followup-chip" onClick={() => onFollowUp(followUp)}>{followUp} ↗</button>)}</div>}
    </div>
  </div>;
}
function TypingIndicator() {
  return <div className="message-group bot-group" id="typingIndicator"><div className="message-avatar"><Icon name="compass" /></div><div className="message-body"><div className="message-author">CampusCompass <span className="bot-label">Thinking</span></div><div className="bot-bubble typing-bubble"><span/><span/><span/></div></div></div>;
}
function HeroArt() {
  return <div className="hero-art" aria-hidden="true">
    <div className="art-halo halo-one"/><div className="art-halo halo-two"/><div className="art-halo halo-three"/><div className="orbit-dot orbit-dot-one"/><div className="orbit-dot orbit-dot-two"/><div className="planet-shadow"/>
    <div className="planet"><div className="planet-shine"/><svg className="hero-compass" viewBox="0 0 140 140"><circle cx="70" cy="70" r="41" fill="none" stroke="currentColor" strokeWidth="1.3" opacity=".58"/><circle cx="70" cy="70" r="59" fill="none" stroke="currentColor" strokeWidth=".7" opacity=".24"/><path d="m87 53-11.5 23-23 11.5L64 64z" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round"/><circle cx="70" cy="70" r="3.5" fill="currentColor"/><path d="M70 8v11m0 102v11M8 70h11m102 0h11" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"/></svg></div>
    <div className="floating-card float-verified"><span className="float-verified-icon"><Icon name="shield"/></span><span><strong>Source-backed</strong><small>Official university links</small></span><Icon name="check" className="icon float-check"/></div>
    <div className="floating-card float-topics"><span className="float-topics-number">10</span><span><strong>Topics covered</strong><small>One smart guide</small></span></div>
    <span className="art-twinkle twinkle-one">✦</span><span className="art-twinkle twinkle-two">✧</span>
  </div>;
}

export default function CampusApp() {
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
  const searchResults = useMemo(() => TOPICS.filter(topic => [topic.title, topic.summary, topic.question, topic.searchTerms].join(' ').toLowerCase().includes(searchText.toLowerCase().trim())), [searchText]);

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
      setMessages(current => [...current, { id: ++messageIdRef.current, role: 'assistant', content: `I couldn't reach the assistant. ${error instanceof Error ? error.message : 'Please try again.'} Check that the Next.js site and the Python API are both running.`, time: formatTime(), mode: 'knowledge-only' }]);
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

  useEffect(() => { try { if (localStorage.getItem('campuscompass-theme') === 'dark') setTheme('dark'); } catch { /* optional */ } }, []);
  useEffect(() => { document.body.dataset.theme = theme; document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'dark' ? '#101525' : '#11152f'); }, [theme]);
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
  useEffect(() => { scrollBottom(); }, [messages, busy, scrollBottom]);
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
  const demoQuestions = [
    { title: 'Resolve a blocked registration', kicker: 'MULTI-STEP', question: 'My scholarship is not showing and I have a registration hold. What should I do?' },
    { title: 'Check graduation readiness', kicker: 'ACADEMIC WORKFLOW', question: 'My degree audit says I am missing a required course. How do I resolve it before graduation?' },
    { title: 'Compare training processes', kicker: 'EXPLAIN & COMPARE', question: 'What is the difference between CPT and OPT? Explain the steps for each.' },
    { title: 'Troubleshoot a full class', kicker: 'DECISION SUPPORT', question: 'The course I need is full. Can I join a waitlist and how do I know I am enrolled?' }
  ];
  function openInfo(name: 'knowledge' | 'about') { setSidebarOpen(false); setDialog(name); }

  return <div className="app-shell">
    {sidebarOpen && <div className="sidebar-scrim" onClick={() => setSidebarOpen(false)} role="presentation"/>}
    <aside className={`sidebar ${sidebarOpen ? 'expanded' : ''}`} aria-label="Main navigation">
      <div className="brand-row"><div className="brand-mark"><Icon name="compass"/></div><div className="brand-copy"><strong>campus<span>compass</span></strong><small>YOUR STUDENT CO-PILOT</small></div><button type="button" className="sidebar-close icon-button" aria-label="Close navigation" onClick={() => setSidebarOpen(false)}><Icon name="x"/></button></div>
      <div className="sidebar-actions"><button type="button" className="new-chat" onClick={reset}><Icon name="plus"/><span>New conversation</span></button><button type="button" className="sidebar-search" onClick={openSearch}><Icon name="search"/><span>Search topics</span><kbd>⌘ K</kbd></button></div>
      <div className="side-label"><span>EXPLORE CAMPUS</span><span>10</span></div>
      <nav className="topic-list" aria-label="Student services topics">{TOPICS.map(topic => <button key={topic.id} type="button" className={`topic ${selectedTopic === topic.id ? 'selected' : ''}`} onClick={() => askTopic(topic)}><span className="topic-icon"><Icon name={topic.icon}/></span><span>{topic.title}</span><Icon name="arrow" className="icon topic-go"/></button>)}</nav>
      <div className="sidebar-grow"/>
      <button type="button" className="knowledge-teaser" onClick={() => openInfo('knowledge')}><span className="knowledge-teaser-top"><span className="knowledge-icon"><Icon name="book"/></span><span className="knowledge-tag">KNOWLEDGE BASE</span><Icon name="arrow-up" className="icon teaser-arrow"/></span><strong>Answers with receipts.</strong><p>Explore how official university sources help power your answers.</p><span className="knowledge-bottom"><span className="pulse-dot"/> {(stats.articles ?? 47) + (stats.officeCards ?? 16)} guides · {stats.manualSections ?? 36} handbook sections <Icon name="arrow"/></span></button>
      <div className="sidebar-footer"><span className="footer-avatar">B</span><span><strong>BUSA 730 · Practical AI</strong><small>Student project / 2026</small></span><span className="footer-dot"/></div>
    </aside>

    <main className="main-panel">
      <header className="topbar"><div className="topbar-left"><button className="icon-button mobile-menu" aria-label="Open navigation" aria-expanded={sidebarOpen} type="button" onClick={() => setSidebarOpen(v => !v)}><Icon name="menu"/></button><span className="topbar-breadcrumb">Workspace <span className="separator">/</span> <strong>Student assistant</strong></span></div>
        <div className="topbar-right"><button className="command-button" type="button" onClick={openSearch}><Icon name="search"/><span>Quick search</span><kbd>Ctrl K</kbd></button><span className="status-badge"><span className="pulse-dot"/><span>{status === 'ai-rag' ? 'AI + RAG ready' : status === 'knowledge-only' ? 'Source-backed mode' : status === 'unavailable' ? 'Server offline' : status === 'waking' ? 'Waking server (up to 1 min)' : 'Checking status'}</span></span><button className="icon-button theme-button" type="button" onClick={toggleTheme} aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}><Icon name={theme === 'dark' ? 'sun' : 'moon'}/></button><button className="icon-button about-button" type="button" aria-label="About CampusCompass" onClick={() => openInfo('about')}><Icon name="info"/></button></div>
      </header>
      <section className="chat-space" ref={scrollRef} aria-label="Chat conversation" onScroll={updateScrollButton}>
        {messages.length === 0 ? <div className="welcome">
          <section className="hero-panel" aria-labelledby="heroTitle"><div className="hero-glow"/><div className="hero-grain"/><div className="hero-content"><div className="hero-pill"><span className="hero-pill-spark"><Icon name="spark"/></span> MEET YOUR CAMPUS CO-PILOT <span className="hero-pill-star">✦</span></div><h1 id="heroTitle">Campus life,<br/><span>minus the maze.</span></h1><p>One helpful place for university questions. Discover the right steps, explore student services, and get answers grounded in official sources.</p><div className="hero-actions"><button className="hero-primary" type="button" onClick={focusComposer}>Start a conversation <Icon name="arrow"/></button><button className="hero-secondary" type="button" onClick={() => document.getElementById('discover')?.scrollIntoView({ behavior: 'smooth', block: 'start' })}>Explore topics <Icon name="arrow-up"/></button></div></div><HeroArt/></section>
          <section className="discover" id="discover"><div className="discover-heading"><div><div className="section-kicker"><span className="kicker-line"/> DISCOVER YOUR CAMPUS</div><h2>What’s on your mind<span className="question-mark">?</span></h2><p>Pick a topic or ask about campus services, study methods, research, and careers.</p></div><div className="section-counter"><span>01</span><span className="counter-line"/><span>10</span></div></div>
            <div className="filters" aria-label="Filter topics">{([['all','All topics'],['academics','Academics'],['finance','Payments & aid'],['support','Student support']] as [Filter,string][]).map(([key,label]) => <button key={key} className={`filter-chip ${topicFilter === key ? 'active' : ''}`} aria-pressed={topicFilter === key} type="button" onClick={() => setTopicFilter(key)}>{label} {key === 'all' && <span>10</span>}</button>)}</div>
            <div className="cards-grid">{visibleTopics.map(topic => <button key={topic.id} className="service-card" type="button" onClick={() => askTopic(topic)}><span className="service-card-head"><span className={`service-icon is-${topic.color}`}><Icon name={topic.icon}/></span><Icon name="arrow-up" className="icon service-arrow"/></span><span className="service-card-kicker">{String(TOPICS.indexOf(topic)+1).padStart(2,'0')} / {topic.kicker}</span><strong>{topic.title}</strong><span className="service-description">{topic.summary}</span></button>)}</div>
            <div className="demo-scenarios"><div className="demo-scenarios-heading"><span className="section-kicker">LIVE DEMO · REAL STUDENT SCENARIOS</span><strong>Try a more complex question</strong><p>Each example demonstrates a different student-services workflow—not just a website redirect.</p></div><div className="demo-scenarios-grid">{demoQuestions.map((sample, index) => <button key={sample.title} type="button" onClick={() => void sendMessage(sample.question)} className="demo-scenario"><span>{String(index + 1).padStart(2,'0')} · {sample.kicker}</span><strong>{sample.title}</strong><Icon name="arrow-up"/></button>)}</div></div><div className="explore-footer"><span><Icon name="spark"/> Not sure where to begin?</span><button type="button" onClick={suggest}>Suggest a question <Icon name="arrow"/></button></div>
          </section>
        </div> : <div className="conversation"><div className="conversation-heading"><div><div className="section-kicker"><span className="kicker-line"/> YOUR SPACE</div><h2>Let’s figure it out <span>together.</span></h2><p>Ask a follow-up anytime. I’ll keep the context of this conversation.</p></div><button className="conversation-new" type="button" onClick={reset}><Icon name="plus"/> New chat</button></div><div className="messages" aria-live="polite" aria-relevant="additions">{messages.map(message => <MessageBubble key={message.id} message={message} onFollowUp={question => void sendMessage(question)} onToast={showToast}/>)}{busy && <TypingIndicator/>}</div></div>}
      </section>
      {showScroll && messages.length > 0 && <button className="scroll-down" type="button" aria-label="Scroll to latest message" onClick={scrollBottom}><Icon name="down"/></button>}
      <div className="composer-wrap"><div className="composer-container"><div className="composer-top"><span><Icon name="spark"/> ASK CAMPUSCOMPASS <span className="answer-style-label">· Answer depth</span></span><div className="answer-style-switch" aria-label="Answer depth">{([['detailed','In-depth'],['concise','Quick'],['checklist','Checklist']] as const).map(([value,label]) => <button type="button" key={value} className={answerStyle === value ? 'active' : ''} aria-pressed={answerStyle === value} onClick={() => setAnswerStyle(value)}>{label}</button>)}</div><span>{draft.length} / 1000</span></div><div className="composer"><label className="visually-hidden" htmlFor="question">Ask about university student services</label><textarea ref={composerRef} id="question" aria-label="Ask your question" placeholder="Type your question about student services..." rows={1} maxLength={1000} value={draft} onChange={changeComposer} onKeyDown={composerKeyDown}/><button className="send-btn" type="button" aria-label={busy ? 'Stop generating response' : 'Send message'} title={busy ? 'Stop response' : 'Send message'} disabled={!busy && !draft.trim()} onClick={() => busy ? stopResponse() : void sendMessage()}><Icon name={busy ? 'stop' : 'arrow'}/></button></div><div className="composer-bottom"><span><Icon name="shield"/> {status === 'ai-rag' ? `Questions are sent to ${providerName(stats.provider)} to write answers. Don’t include personal details.` : 'Please don’t share personal or financial information.'}</span><span>Enter to send <span className="keyboard-bullet">·</span> Shift + Enter for new line</span></div></div><div className="bottom-note">Educational BUSA 730 prototype, not an official New York Tech service. University references reviewed December 2026. In a crisis, call or text 988 or call 911. Verify critical dates and policies.</div></div>
    </main>

    <dialog key={dialog ?? 'closed'} className={`modal ${dialog === 'search' ? 'search-modal' : 'info-modal'}`} ref={dialogRef} aria-label={dialog === 'search' ? 'Search campus topics' : dialog === 'knowledge' ? 'Knowledge base' : 'About CampusCompass'} onClose={() => setDialog(null)} onClick={event => { if (event.target === event.currentTarget) closeDialog(); }}>
      {dialog === 'search' && <><div className="search-modal-input"><Icon name="search"/><label className="visually-hidden" htmlFor="searchInput">Search campus topics</label><input ref={searchRef} type="search" id="searchInput" autoComplete="off" maxLength={100} placeholder="Search campus topics..." value={searchText} onChange={event => setSearchText(event.target.value)}/><button className="keycap" type="button" onClick={closeDialog}>ESC</button></div><div className="search-results-label">QUICK ACTIONS <span>SELECT TO ASK</span></div><div className="search-results">{searchResults.length ? searchResults.map(topic => <button type="button" className="search-result" key={topic.id} onClick={() => askTopic(topic)}><span className={`service-icon is-${topic.color}`}><Icon name={topic.icon}/></span><span><strong>{topic.title}</strong><small>{topic.summary}</small></span><Icon name="arrow"/></button>) : <div className="search-empty">No matching topics. Try “graduation”, “tuition”, or “OPT”.</div>}</div><div className="search-dialog-footer"><span><Icon name="shield"/> Official-source guidance</span><span>8 student service topics</span></div></>}
      {dialog === 'knowledge' && <><div className="modal-header"><span className="modal-visual"><Icon name="book"/></span><button type="button" className="icon-button" aria-label="Close knowledge base" onClick={closeDialog}><Icon name="x"/></button></div><div className="section-kicker">BEHIND EVERY ANSWER</div><h2>Grounded, not guessed.</h2><p>CampusCompass uses a carefully structured, curated knowledge base based on official New York Tech reference pages. It gives you source links so you can check the information yourself.</p><div className="modal-stats"><div><strong>10</strong><span>student intents</span></div><div><strong>{(stats.articles ?? 47) + (stats.officeCards ?? 16)}</strong><span>articles &amp; office guides</span></div><div><strong>{stats.manualSections ?? 36}</strong><span>handbook sections from 7 manuals</span></div></div><div className="kb-sections">{[['01','Academic services','Registration, calendar, advising and degree planning'],['02','Student accounts & aid','Tuition, payments, financial aid and account troubleshooting'],['03','International student services','CPT, OPT, travel-document process education'],['04','Graduation & records','Graduation, degree conferral and transcripts'],['05','Troubleshooting playbooks','Waitlists, holds, missing credits and complex situations']].map(([number,title,description]) => <div key={number}><span className="kb-number">{number}</span><span><strong>{title}</strong><small>{description}</small></span></div>)}</div><a className="modal-external" href={sourceHome} target="_blank" rel="noopener noreferrer">Open official Student Service HUB <Icon name="arrow-up"/></a></>}
      {dialog === 'about' && <><div className="modal-header"><span className="modal-visual"><Icon name="compass"/></span><button type="button" className="icon-button" aria-label="Close about dialog" onClick={closeDialog}><Icon name="x"/></button></div><div className="section-kicker">THE IDEA BEHIND IT</div><h2>Meet CampusCompass AI.</h2><p>A BUSA 730 educational chatbot prototype designed to make student-service information easier to navigate. It is <strong>not</strong> an official university service and cannot view student accounts.</p><div className="about-flow"><div><span>01</span><strong>Understand</strong><small>Identify the question and its student-service intent.</small></div><div><span>02</span><strong>Retrieve</strong><small>Rank relevant campus guides and recognize follow-up context.</small></div><div><span>03</span><strong>Answer</strong><small>Explain the actual steps; cite references and offer the next question.</small></div></div><div className="modal-callout"><Icon name="info"/><p>Without an AI API key, the site offers prepared, retrieval-backed responses. With server-side AI enabled, it generates grounded answers from the retrieved passages. It does not provide predictions, personal immigration eligibility judgments, medical, legal, or financial advice. Do not share private identifiers.</p></div><button className="modal-external modal-dismiss" type="button" onClick={closeDialog}>Got it <Icon name="check"/></button></>}
    </dialog>
    {toast && <div className="toast" role="status">{toast}</div>}
  </div>;
}
