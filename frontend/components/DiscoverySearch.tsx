'use client';

import {useEffect, useState, type FormEvent} from 'react';
import Link from 'next/link';
import {useRouter, useSearchParams} from 'next/navigation';
import {
  ArrowRight, ArrowUpRight, BellPlus, BookOpen, Compass, ExternalLink, FileText,
  Lightbulb, MapPin, Package, Search, Sparkles,
} from 'lucide-react';
import {api} from '@/lib/api';
import {Card} from './ui';
import ItemVisual from './ItemVisual';

const SERVO_SOURCES = [
  {title:'Servo Motor Basics with Arduino',source:'Arduino documentation',url:'https://docs.arduino.cc/learn/electronics/servo-motors',body:'Wiring, power, and beginner examples.'},
  {title:'SG90 Digital specifications',source:'TowerPro manufacturer',url:'https://towerpro.com.tw/product/sg90-7/',body:'Manufacturer operating voltage and dimensions.'},
  {title:'MG996R specifications',source:'TowerPro manufacturer',url:'https://towerpro.com.tw/product/mg996r/',body:'Manufacturer torque, current and voltage specifications.'},
];

function SectionTitle({eyebrow,title,count}:{eyebrow:string;title:string;count?:number}) {
  return <div className="mb-4 flex flex-wrap items-end justify-between gap-2"><div><p className="eyebrow mb-1">{eyebrow}</p><h2 className="display-title text-[28px] font-bold sm:text-[34px]">{title}</h2></div>{count!==undefined&&<span className="border border-[color:var(--line)] px-3 py-1 text-[10px] font-bold text-[color:var(--quiet)]">{count} found</span>}</div>;
}

export default function DiscoverySearch({user,toast}:{user:any;toast:(value:string)=>void}) {
  const params=useSearchParams();
  const router=useRouter();
  const query=params.get('q')?.trim()||'';
  const [input,setInput]=useState(query);
  const [results,setResults]=useState<any>(null);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');
  const [subscribed,setSubscribed]=useState(false);
  useEffect(()=>setInput(query),[query]);
  useEffect(()=>{
    if(query.length<2){setResults(null);return}
    let active=true;
    setLoading(true);setError('');setSubscribed(false);
    api('/search?q='+encodeURIComponent(query)).then(value=>{if(active)setResults(value)}).catch(e=>{if(active)setError(e.message)}).finally(()=>{if(active)setLoading(false)});
    return()=>{active=false};
  },[query]);
  function submit(e:FormEvent){e.preventDefault();if(input.trim().length>1)router.push('/search?q='+encodeURIComponent(input.trim()))}
  async function follow(){
    if(!user){toast('Sign in to get listing alerts.');router.push('/login');return}
    try{
      await api('/search/subscriptions',{method:'POST',body:JSON.stringify({query})});
      setSubscribed(true);toast('You will be notified when a matching item is listed.');
    }catch(e:any){toast(e.message)}
  }
  const servo=/\b(servo|servomotor|sg90|mg996r)\b/i.test(query);
  const campusCount=(results?.items?.length||0)+(results?.reports?.length||0)+(results?.resources?.length||0)+(results?.requests?.length||0);
  return <div className="space-y-10">
    <section className="grid border border-[color:var(--line)] bg-[color:var(--panel)] lg:grid-cols-[1.25fr_.75fr]">
      <div className="min-w-0 p-6 sm:p-9"><p className="eyebrow">01 / CAMPUS DISCOVERY</p><h1 className="display-title mt-6 text-[43px] font-black sm:text-[63px]">Find it. Learn it.<br/><span className="text-[color:var(--accent)]">Make it happen.</span></h1><p className="muted mt-5 max-w-xl">One search across shared items, missing belongings, question papers and student requests.</p></div>
      <div className="flex flex-col justify-end border-t border-[color:var(--line)] p-6 sm:p-9 lg:border-l lg:border-t-0"><p className="eyebrow">WHAT ARE YOU LOOKING FOR? →</p><form onSubmit={submit} className="mt-5 flex border border-[color:var(--line)] bg-[color:var(--canvas)]"><Search size={18} className="ml-3 mt-3 shrink-0 text-[color:var(--accent)]"/><input value={input} onChange={e=>setInput(e.target.value)} className="min-w-0 flex-1 bg-transparent p-3 text-[11px] outline-none" aria-label="Search CampusLoop" placeholder="servo motor, lab coat, Automata..."/><button type="submit" className="border-l border-[color:var(--line)] px-4 text-[11px] font-bold text-[color:var(--accent)]">SEARCH</button></form><p className="mt-5 text-[10px] font-bold uppercase tracking-[.1em] text-[color:var(--quiet)]">TRY A SEARCH</p><div className="mt-2 flex flex-wrap gap-2">{['servo motor','scientific calculator','Automata Theory'].map(term=><button key={term} onClick={()=>router.push('/search?q='+encodeURIComponent(term))} className="border border-[color:var(--line)] px-2.5 py-1.5 text-[10px] font-semibold transition hover:border-[color:var(--accent)]">{term}</button>)}</div></div>
    </section>
    {!query ? <Card className="p-8 text-center"><Lightbulb size={30} className="mx-auto text-[color:var(--accent)]"/><h2 className="mt-3 text-xl font-bold">What are you looking for?</h2><p className="muted mt-2">Search a campus item, a missing belonging, a subject, or a question.</p></Card> :
    loading ? <div className="grid gap-4 md:grid-cols-3">{[1,2,3].map(i=><div key={i} className="skeleton h-60"/>)}</div> :
    error ? <Card className="p-7"><h2 className="font-bold">Search is taking a moment.</h2><p className="muted mt-2">{error}</p><button onClick={()=>router.refresh()} className="btn-secondary mt-4">Try again</button></Card> :
    <>
      <div className="flex flex-wrap items-center justify-between gap-3"><p className="text-sm font-semibold text-[#6d6479] dark:text-[#c8bdd5]">Results for <b className="text-[#242039] dark:text-white">“{query}”</b> · Detected: {results?.intent||'general'}</p><span className="rounded-full bg-[#dff6e8] px-3 py-1 text-xs font-bold text-[#26734e]">Campus data only · never invented</span></div>

      <section>
        <SectionTitle eyebrow="Real campus inventory" title="Available on campus" count={results?.items?.length||0}/>
        {results?.items?.length ? <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{results.items.map((item:any)=><Card key={item.id} className="group overflow-hidden"><ItemVisual item={item} className="h-44 w-full"/><div className="p-4"><p className="eyebrow">{item.category}</p><h3 className="mt-1 font-bold">{item.name}</h3><p className="muted mt-1 flex items-center gap-1"><MapPin size={13}/>{item.pickup_location}</p><Link href={`/borrow/browse?item=${item.id}`} className="mt-4 inline-flex items-center gap-1 text-sm font-extrabold text-[color:var(--accent)]">Request to borrow <ArrowRight size={15}/></Link></div></Card>)}</div> :
        <Card className="surface-peach flex flex-col gap-4 border-0 p-6 sm:flex-row sm:items-center sm:justify-between"><div><h3 className="text-lg font-bold">Not in the campus inventory yet.</h3><p className="muted mt-1">Post a request so other students can help. We won’t pretend it is available.</p></div><Link href={`/borrow/request-item?title=${encodeURIComponent(query)}`} className="btn-primary shrink-0">Post a need <ArrowRight size={16}/></Link></Card>}
      </section>

      {servo && <section className="grid gap-5 lg:grid-cols-12">
        <Card className="surface-butter border-0 p-6 lg:col-span-7">
          <p className="eyebrow">Quick knowledge · source-backed</p><h2 className="display-title mt-2 text-[31px] font-bold">Servo motor, in a minute.</h2>
          <p className="mt-4 text-sm leading-7">A servo is an actuator that moves to a controlled position. A controller sends position commands as timed pulses; the motor and feedback mechanism hold the requested angle. Hobby servos are common in robotics and small mechanisms.</p>
          <div className="mt-5 grid gap-3 sm:grid-cols-2"><div className="rounded-2xl bg-white/75 p-4 dark:bg-[color:var(--panel-raised)]"><b className="text-sm">Typical models</b><p className="muted mt-1">TowerPro lists its SG90 Digital at 4.8 V and MG996R at 4.8–6.6 V. Check the specific manufacturer sheet before wiring.</p></div><div className="rounded-2xl bg-white/75 p-4 dark:bg-[color:var(--panel-raised)]"><b className="text-sm">Works with</b><p className="muted mt-1">Arduino boards and other controllers can generate the control signal. Use an appropriate external power supply for the servo.</p></div></div>
          <p className="mt-4 text-xs text-[#746782] dark:text-[color:var(--ink)]">Sources: <a target="_blank" rel="noopener noreferrer" className="underline" href={SERVO_SOURCES[0].url}>Arduino</a>, <a target="_blank" rel="noopener noreferrer" className="underline" href={SERVO_SOURCES[1].url}>TowerPro SG90</a>, <a target="_blank" rel="noopener noreferrer" className="underline" href={SERVO_SOURCES[2].url}>TowerPro MG996R</a>. This card is curated, not live campus inventory.</p>
        </Card>
        <Card className="surface-mint border-0 p-6 lg:col-span-5"><p className="eyebrow">Learn & build</p><h2 className="display-title mt-2 text-[29px] font-bold">Start your next build.</h2><div className="mt-5 space-y-3">{SERVO_SOURCES.map(source=><a key={source.url} href={source.url} target="_blank" rel="noopener noreferrer" className="flex items-start justify-between gap-3 rounded-2xl bg-white/75 p-3 dark:bg-[color:var(--panel-raised)]"><span><b className="block text-sm">{source.title}</b><span className="muted">{source.source} · {source.body}</span></span><ExternalLink size={16} className="shrink-0 text-[#476d58]"/></a>)}</div></Card>
      </section>}

      {results?.related_items?.length>0&&<section><SectionTitle eyebrow="Related campus gear" title="Close to what you need"/><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{results.related_items.map((item:any)=><Link key={item.id} href={`/borrow/browse?item=${item.id}`} className="rounded-2xl border border-[#e7e0ec] bg-white p-4 text-sm font-bold transition hover:-translate-y-1 dark:border-[#41394e] dark:bg-[#242132]">{item.name}<span className="muted mt-1 block">{item.pickup_location}</span></Link>)}</div></section>}

      {results?.related_terms?.length>0&&<section><SectionTitle eyebrow="Keep exploring" title="Related searches"/><div className="flex flex-wrap gap-2">{results.related_terms.map((term:string)=><button key={term} onClick={()=>router.push('/search?q='+encodeURIComponent(term))} className="rounded-full bg-[color:var(--panel-raised)] px-4 py-2 text-sm font-bold text-[color:var(--accent)] dark:bg-[color:var(--panel-raised)] dark:text-[color:var(--ink)]">{term} <ArrowUpRight size={14} className="inline"/></button>)}</div></section>}

      {results?.requests?.length>0&&<section><SectionTitle eyebrow="Students are asking" title="Request board" count={results.requests.length}/><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{results.requests.map((request:any)=><Card key={request.id} className="p-5"><h3 className="font-bold">{request.title}</h3><p className="muted mt-2">{request.message}</p><p className="mt-4 text-xs font-semibold text-[#7a4cdb]">Requested by {request.requester?.display_name}</p></Card>)}</div></section>}

      {results?.reports?.length>0&&<section><SectionTitle eyebrow="Lost & found network" title="Possible reports" count={results.reports.length}/><div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{results.reports.map((report:any)=><Card key={report.id} className="overflow-hidden"><ItemVisual report={report} className="h-36 w-full"/><div className="p-4"><span className="eyebrow">{report.kind} · {report.location}</span><h3 className="mt-2 font-bold">{report.name}</h3><Link href="/lost-found" className="mt-3 inline-flex items-center gap-1 text-sm font-bold text-[color:var(--accent)]">See report <ArrowRight size={15}/></Link></div></Card>)}</div></section>}

      {(results?.resources?.length>0||results?.questions?.length>0)&&<section><SectionTitle eyebrow="Academic library" title="Study resources" count={(results.resources?.length||0)+(results.questions?.length||0)}/><div className="grid gap-3 lg:grid-cols-2">{results.resources?.map((resource:any)=><Link key={resource.id} href={`/academics/resource/${resource.id}`} className="flex items-center gap-3 rounded-2xl border border-[#e7e0ec] bg-white p-4 dark:border-[#41394e] dark:bg-[#242132]"><FileText className="shrink-0 text-[#7044df]"/><span className="min-w-0"><b className="line-clamp-1 text-sm">{resource.title}</b><span className="muted block">{resource.subject} · {resource.synthetic?'Synthetic demo':'Student upload'}</span></span><ArrowUpRight className="ml-auto shrink-0" size={16}/></Link>)}{results.questions?.slice(0,4).map((question:any)=><Link key={question.id} href={`/academics/resource/${question.resource_id}`} className="rounded-2xl border border-[#e7e0ec] bg-white p-4 text-sm dark:border-[#41394e] dark:bg-[#242132]"><b>Question · {question.topic}</b><p className="muted mt-1 line-clamp-2">{question.text}</p><span className="mt-2 block text-xs font-bold text-[color:var(--accent)]">{question.title} · p. {question.page}</span></Link>)}</div></section>}

      <section className="surface-lavender rounded-[28px] p-6 sm:p-8"><SectionTitle eyebrow="Can't find it on campus?" title="Keep the loop moving."/><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><Link href={`/borrow/request-item?title=${encodeURIComponent(query)}`} className="rounded-2xl bg-white/80 p-4 text-sm font-bold dark:bg-[color:var(--panel-raised)]"><Package className="mb-3 text-[color:var(--accent)]"/>Post a borrowing request <ArrowRight size={15} className="mt-2"/></Link><button onClick={follow} disabled={subscribed} className="rounded-2xl bg-white/80 p-4 text-left text-sm font-bold disabled:opacity-60 dark:bg-[color:var(--panel-raised)]"><BellPlus className="mb-3 text-[color:var(--accent)]"/>{subscribed?'Alert saved':'Notify me when listed'} <ArrowRight size={15} className="mt-2"/></button><Link href="/borrow/browse" className="rounded-2xl bg-white/80 p-4 text-sm font-bold dark:bg-[color:var(--panel-raised)]"><Compass className="mb-3 text-[color:var(--accent)]"/>Browse all campus items <ArrowRight size={15} className="mt-2"/></Link><Link href="/borrow/request-item" className="rounded-2xl bg-white/80 p-4 text-sm font-bold dark:bg-[color:var(--panel-raised)]"><Sparkles className="mb-3 text-[color:var(--accent)]"/>Ask the campus community <ArrowRight size={15} className="mt-2"/></Link></div></section>

      <Card className="p-5"><p className="eyebrow">Public sources</p><h2 className="mt-1 font-bold">Want to research beyond campus?</h2><p className="muted mt-1">Open a source directly and search there. Your CampusLoop search words are not sent to these services.</p><div className="mt-4 flex flex-wrap gap-2">{[['Wikipedia','https://www.wikipedia.org/'],['GitHub','https://github.com/'],['Open Library','https://openlibrary.org/']].map(([name,url])=><a key={name} href={url} target="_blank" rel="noopener noreferrer" className="btn-secondary">{name} <ExternalLink size={14}/></a>)}</div></Card>

      {campusCount===0&&!servo&&<p className="text-center text-sm text-[#746b7d] dark:text-[#c8bed4]">No matching campus records yet. The request board and listing alert above can help.</p>}
    </>}
  </div>;
}
