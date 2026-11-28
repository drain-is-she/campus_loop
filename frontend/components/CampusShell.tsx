'use client';

import {useEffect,useState,type ReactNode} from 'react';
import Link from 'next/link';
import {usePathname} from 'next/navigation';
import {motion,useReducedMotion} from 'framer-motion';
import {Bell,BookOpenText,Compass,HeartHandshake,Home,LogOut,Menu,Moon,Search,Sun,Trophy,UserRound,X,MessageCircle} from 'lucide-react';

type Props={children:ReactNode;user:any;logout:()=>void;theme:string;toggleTheme:()=>void};
const primary=[
  {href:'/dashboard',label:'Campus home',short:'Home',icon:Home},
  {href:'/borrow/browse',label:'Borrow & lend',short:'Borrow',icon:HeartHandshake},
  {href:'/lost-found',label:'Lost & found',short:'Lost',icon:Compass},
  {href:'/academics/browse',label:'Study hub',short:'Study',icon:BookOpenText},
];
const more=[
  {href:'/search',label:'Explore campus',icon:Search},
  {href:'/messages',label:'Messages',icon:MessageCircle},
  {href:'/notifications',label:'Notifications',icon:Bell},
  {href:'/leaderboard',label:'Campus heroes',icon:Trophy},
  {href:'/profile',label:'Your profile',icon:UserRound},
];
function active(path:string,href:string){return path===href||(href!=='/dashboard'&&path.startsWith(href.split('/').slice(0,2).join('/')+'/'))}
export default function CampusShell({children,user,logout,theme,toggleTheme}:Props){
  const path=usePathname()||'/';
  const immersive=path==='/'||path==='/dashboard';
  const [menuOpen,setMenuOpen]=useState(false);
  const reduce=useReducedMotion();
  useEffect(()=>setMenuOpen(false),[path]);
  return <div className={`min-h-screen text-[color:var(--ink)] ${immersive?'cl-shell-home':''}`} style={{background:'var(--canvas)'}}>
    <div className="cl-topline flex h-8 items-center justify-between border-b border-[color:var(--line)] px-5 text-[9px] uppercase tracking-[.13em] text-[color:var(--quiet)] sm:px-8 lg:px-12"><span>Bennett University / Student community</span><span className="hidden sm:block">Share · Find · Learn</span></div>
    <header className="cl-header sticky top-0 z-40 border-b border-[color:var(--line)] bg-[color:var(--canvas)]/95">
      <div className="mx-auto flex h-[76px] max-w-[1480px] items-center gap-4 px-4 sm:px-8 lg:px-12">
        <Link href={user?'/dashboard':'/'} className="flex shrink-0 items-center gap-3" aria-label="CampusLoop home"><span className="cl-brand-mark">CL</span><span><span className="cl-brand-name">CAMPUSLOOP</span><span className="cl-brand-sub">THE STUDENT EXCHANGE</span></span></Link>
        <nav aria-label="Main navigation" className="ml-auto hidden items-center gap-1 lg:flex">{primary.map(({href,label})=><Link key={href} href={href} className={`cl-nav-link border-b px-3 py-2 font-mono text-[10px] font-semibold uppercase tracking-[.09em] transition-colors ${active(path,href)?'cl-nav-active border-[color:var(--accent)] text-[color:var(--ink)]':'border-transparent text-[color:var(--quiet)]'}`}>{label}</Link>)}</nav>
        <div className="ml-auto flex shrink-0 items-center gap-1 lg:ml-4">
          <Link href="/search" aria-label="Search campus" className="icon-button"><Search size={18}/></Link>
          <button onClick={toggleTheme} aria-label={theme==='dark'?'Use light mode':'Use dark mode'} className="icon-button hidden sm:grid">{theme==='dark'?<Sun size={17}/>:<Moon size={17}/>}</button>
          {user&&<Link href="/notifications" aria-label="Notifications" className="icon-button hidden sm:grid"><Bell size={17}/></Link>}
          {user?<Link href="/profile" className="ml-2 hidden items-center gap-2 border border-[color:var(--line)] px-3 py-2 font-mono text-[10px] font-semibold uppercase tracking-[.05em] hover:border-[color:var(--accent)] sm:flex"><UserRound size={15}/><span className="max-w-20 truncate">{user.display_name?.split(' ')[0]}</span></Link>:<Link href="/login" className="btn-primary ml-2 hidden sm:inline-flex">Join the loop <ArrowUpRightIcon/></Link>}
          <button className="icon-button lg:hidden" aria-label={menuOpen?'Close menu':'Open menu'} aria-expanded={menuOpen} onClick={()=>setMenuOpen(!menuOpen)}>{menuOpen?<X size={21}/>:<Menu size={21}/>}</button>
        </div>
      </div>
      {menuOpen&&<nav aria-label="Mobile navigation" className="cl-mobile-menu max-h-[calc(100dvh-5rem)] overflow-y-auto border-t border-[color:var(--line)] bg-[color:var(--panel)] p-4 lg:hidden"><div className="mx-auto grid max-w-[700px] grid-cols-1 gap-1 sm:grid-cols-2">{[...primary,...more,...(user?.role==='admin'?[{href:'/admin',label:'Admin studio',icon:Trophy}]:[])].map(({href,label,icon:Icon})=><Link key={href} href={href} className="flex items-center gap-3 border-b border-[color:var(--line)] p-3 text-[12px] font-medium hover:text-[color:var(--accent)]" onClick={()=>setMenuOpen(false)}><Icon size={17} className="text-[color:var(--accent)]"/>{label}</Link>)}<button className="flex items-center gap-3 border-b border-[color:var(--line)] p-3 text-left text-[12px]" onClick={toggleTheme}>{theme==='dark'?<Sun size={17}/>:<Moon size={17}/>} {theme==='dark'?'Light mode':'Dark mode'}</button>{user?<button onClick={()=>{setMenuOpen(false);logout()}} className="flex items-center gap-3 border-b border-[color:var(--line)] p-3 text-left text-[12px]"><LogOut size={17}/> Sign out</button>:<Link href="/login" className="btn-primary mt-3 sm:col-span-2">Join the loop</Link>}</div></nav>}
    </header>
    <motion.main key={path} initial={{opacity:0}} animate={{opacity:1}} transition={{duration:reduce?0:.35}} className={`cl-main min-w-0 ${immersive?'':'mx-auto max-w-[1400px] px-4 pb-24 pt-9 sm:px-8 lg:px-12 lg:pb-16 lg:pt-12'}`}>{children}</motion.main>
    <footer className="cl-footer mx-auto flex max-w-[1400px] flex-col gap-5 border-t border-[color:var(--line)] px-4 py-9 text-[10px] uppercase tracking-[.1em] text-[color:var(--quiet)] sm:flex-row sm:items-center sm:justify-between sm:px-8 lg:px-12"><span>CampusLoop / Share · Find · Learn</span><span>Student community demo · Bennett University</span></footer>
    <nav aria-label="Quick navigation" className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-5 border-t border-[color:var(--line)] bg-[color:var(--canvas)]/95 px-1 pb-[max(.5rem,env(safe-area-inset-bottom))] pt-2 backdrop-blur-xl lg:hidden">{[...primary,{href:'/search',label:'Explore',short:'Explore',icon:Search}].map(({href,short,icon:Icon})=><Link key={href} href={href} className={`flex min-w-0 flex-col items-center gap-1 border-t-2 px-1 py-1.5 font-mono text-[9px] font-semibold ${active(path,href)?'border-[color:var(--accent)] text-[color:var(--accent)]':'border-transparent text-[color:var(--quiet)]'}`}><Icon size={19}/><span className="truncate">{short}</span></Link>)}</nav>
  </div>;
}
function ArrowUpRightIcon(){return <span aria-hidden="true">↗</span>}
