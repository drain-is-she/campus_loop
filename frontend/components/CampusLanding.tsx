'use client';

import {useEffect,useState,type FormEvent} from 'react';
import Link from 'next/link';
import {useRouter} from 'next/navigation';
import {motion,useReducedMotion} from 'framer-motion';
import {ArrowDown,ArrowRight,ArrowUpRight,BookOpen,Compass,MapPin,Package,Search} from 'lucide-react';
import {api} from '@/lib/api';
import ItemVisual from './ItemVisual';

const features=[
  {number:'01',title:'Borrow & lend',copy:'The useful things you need are already around you.',href:'/borrow/browse',image:'/images/demo-electronics.png',alt:'Shared electronics on a student desk'},
  {number:'02',title:'Lost & found',copy:'A more thoughtful way to find what went missing.',href:'/lost-found',image:'/images/demo-bottle.png',alt:'A water bottle on a campus desk'},
  {number:'03',title:'Study together',copy:'Past papers, notes and ideas for what comes next.',href:'/academics/browse',image:'/images/demo-book.png',alt:'Study materials and a notebook'},
];

export default function CampusLanding(){
  const router=useRouter();
  const reduce=useReducedMotion();
  const [query,setQuery]=useState('');
  const [scope,setScope]=useState('all');
  const [area,setArea]=useState('all');
  const [data,setData]=useState<any>(null);
  useEffect(()=>{let active=true;Promise.all([api('/stats'),api('/items?limit=4')]).then(([stats,items])=>{if(active)setData({stats,items})}).catch(()=>{});return()=>{active=false}},[]);
  function search(e:FormEvent){
    e.preventDefault();
    const direct:Record<string,string>={all:'/search',borrow:'/borrow/browse',lost:'/lost-found',study:'/academics/browse'};
    if(!query.trim()&&area==='all'){router.push(direct[scope]);return}
    const intent:Record<string,string>={all:'',borrow:'borrow',lost:'lost',study:'papers'};
    const terms=[intent[scope],query.trim(),area==='all'?'':area].filter(Boolean).join(' ');
    router.push('/search?q='+encodeURIComponent(terms));
  }
  const stats=[
    ['Students in the loop',data?.stats?.active_students],
    ['Items shared',data?.stats?.items_shared],
    ['Belongings reunited',data?.stats?.belongings_recovered],
    ['Study resources',data?.stats?.papers_uploaded],
  ];
  return <>
    <section className="cl-hero" aria-label="Welcome to CampusLoop">
      <div className="cl-hero-media" aria-hidden="true"/>
      <div className="cl-hero-content cl-wrap">
        <motion.div initial={{opacity:0,y:22}} animate={{opacity:1,y:0}} transition={{duration:reduce?0:.72,ease:[.22,1,.36,1]}}>
          <p className="cl-section-kicker" style={{color:'#dfbc8f'}}>A BETTER WAY TO SHARE CAMPUS LIFE</p>
          <h1 className="cl-hero-title">Everything you need,<br/>already <em>around you.</em></h1>
          <p className="cl-hero-copy">Borrow from someone nearby. Reunite a lost belonging. Find the paper that helps you prepare. CampusLoop brings the best of student life together.</p>
        </motion.div>
        <form className="cl-hero-search" onSubmit={search}>
          <div className="cl-search-field"><label htmlFor="home-query">What are you looking for?</label><input id="home-query" value={query} onChange={e=>setQuery(e.target.value)} placeholder="Try a calculator, notes or a lost bottle"/></div>
          <div className="cl-search-field"><label htmlFor="home-scope">Explore</label><select id="home-scope" value={scope} onChange={e=>setScope(e.target.value)}><option value="all">Everything</option><option value="borrow">Shared items</option><option value="lost">Lost & found</option><option value="study">Study resources</option></select></div>
          <div className="cl-search-field"><label htmlFor="home-area">Campus area</label><select id="home-area" value={area} onChange={e=>setArea(e.target.value)}><option value="all">Anywhere</option><option value="library">Library</option><option value="hostel">Hostel</option><option value="labs">Labs</option><option value="sports">Sports</option></select></div>
          <button type="submit" className="cl-search-button"><Search size={16}/> Search</button>
        </form>
        <div className="cl-hero-footer"><span>Bennett University · Student community</span><a href="#discover" className="inline-flex items-center gap-2">Discover campus <ArrowDown size={13}/></a></div>
      </div>
    </section>

    <div className="cl-wrap cl-stats">{stats.map(([label,value])=><div className="cl-stat" key={String(label)}><strong>{value??'—'}</strong><span>{label}</span></div>)}</div>

    <section id="discover" className="cl-wrap cl-section cl-intro">
      <div><p className="cl-section-kicker">MORE THAN A MARKETPLACE</p><h2 className="cl-section-title mt-6">Campus works better when we <span style={{color:'var(--accent)'}}>help each other.</span></h2><p className="cl-section-copy mt-7">That spare charger, the water bottle someone found, the notes that made a difficult topic click: small acts of sharing make the whole campus feel closer.</p><Link className="cl-text-link mt-9" href="/login">Join the community <ArrowUpRight size={15}/></Link></div>
      <div className="cl-intro-photo"><img src="/images/demo-electronics.png" alt="Useful electronics shared between students"/><span className="cl-photo-caption">01 / A little help goes a long way</span></div>
    </section>

    <section className="cl-wrap cl-section" style={{paddingTop:0}}><div className="mb-9 flex flex-wrap items-end justify-between gap-5"><div><p className="cl-section-kicker">EXPLORE CAMPUSLOOP</p><h2 className="cl-section-title mt-4">One campus. Many ways to connect.</h2></div><p className="cl-section-copy">Everything you need to share, find and learn is one click away.</p></div><div className="cl-feature-grid">{features.map(feature=><Link className="cl-feature-card" key={feature.href} href={feature.href}><img src={feature.image} alt={feature.alt}/><div className="cl-feature-card-content"><span className="cl-section-kicker" style={{color:'#e4c39b'}}>{feature.number} / EXPLORE</span><h3>{feature.title}</h3><p>{feature.copy}</p><ArrowUpRight className="cl-arrow" size={25}/></div></Link>)}</div></section>

    <section className="cl-wrap cl-section" style={{paddingTop:15}}><div className="mb-9 flex flex-wrap items-end justify-between gap-5"><div><p className="cl-section-kicker">FRESHLY SHARED</p><h2 className="cl-section-title mt-4">Good things, just around the corner.</h2></div><Link className="cl-text-link" href="/borrow/browse">Browse all items <ArrowUpRight size={15}/></Link></div><div className="cl-listing-grid">{data?.items?.slice(0,4).map((item:any)=><Link className="cl-listing" key={item.id} href={`/borrow/browse?item=${item.id}`}><div className="cl-listing-media"><ItemVisual item={item} className="h-full w-full"/></div><div className="cl-listing-body"><p className="cl-section-kicker">{item.category}</p><h3>{item.name}</h3><p className="cl-listing-location"><MapPin size={13}/>{item.pickup_location}</p><div className="cl-listing-bottom"><span>View item</span><ArrowUpRight size={15}/></div></div></Link>)}{!data?.items&&Array.from({length:4},(_,i)=><div className="cl-listing skeleton h-[350px]" key={i}/>)}</div></section>

    <section className="cl-cta"><div className="cl-wrap py-16"><p className="cl-section-kicker" style={{color:'#e4c39b'}}>THE STUDY HUB</p><h2>Knowledge is better when it moves.</h2><p>Explore papers, notes and useful resources shared by the campus community.</p><Link href="/academics/browse" className="btn-primary">Explore study resources <ArrowRight size={15}/></Link></div></section>
    <section className="cl-wrap cl-section grid gap-8 md:grid-cols-[1fr_auto] md:items-end"><div><p className="cl-section-kicker">KEEP THE LOOP GOING</p><h2 className="cl-section-title mt-4">Have something useful? Pass it on.</h2><p className="cl-section-copy mt-5">The next great campus moment might begin with something you already own.</p></div><Link href="/borrow/list-item" className="btn-primary justify-self-start">Share an item <ArrowUpRight size={16}/></Link></section>
  </>;
}
