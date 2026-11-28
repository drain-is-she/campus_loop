'use client';

import {useEffect, useState} from 'react';
import Image from 'next/image';
import {BookOpen, Package, Sparkles} from 'lucide-react';
import {API, getSession} from '@/lib/api';

const ITEM_PHOTOS: [RegExp, string][] = [
  [/esp32|raspberry/i, '/images/demo-esp32.png'],
  [/arduino|breadboard|robotic|solder/i, '/images/demo-arduino.png'],
  [/calculator|casio/i, '/images/demo-calculator.png'],
  [/lab coat|goggles/i, '/images/demo-labcoat.png'],
  [/textbook|programming|book/i, '/images/demo-book.png'],
  [/badminton|football|shuttle|sports/i, '/images/demo-sports.png'],
  [/charger|hdmi|usb|adapter|hub|electronics/i, '/images/demo-electronics.png'],
  [/hostel|kettle|lamp|laptop stand/i, '/images/demo-hostel.png'],
];
const REPORT_PHOTOS: [RegExp, string][] = [
  [/earbud|earphone|headphone/i, '/images/demo-earbuds.png'],
  [/bottle/i, '/images/demo-bottle.png'],
  [/charger|adapter/i, '/images/demo-electronics.png'],
];

export default function ItemVisual({
  item, report, className = 'h-48', priority = false,
}: {item?: any; report?: any; className?: string; priority?: boolean}) {
  const row = item || report;
  const serverPhoto = item?.images?.[0] ? `/items/${item.id}/images/${item.images[0].id}` :
    report?.image_key ? `/lost-found/${report.id}/image` : null;
  const [uploaded, setUploaded] = useState('');
  useEffect(() => {
    if (!serverPhoto) return;
    let active = true;
    let objectUrl = '';
    const session = getSession();
    const headers: Record<string,string> = {};
    if (session?.token) headers.Authorization = `Bearer ${session.token}`;
    if (session?.demoUser) headers['X-Demo-User'] = String(session.demoUser);
    fetch(API + serverPhoto, {headers}).then(response => {
      if (!response.ok) throw new Error('Photo unavailable');
      return response.blob();
    }).then(blob => {
      objectUrl = URL.createObjectURL(blob);
      if (active) setUploaded(objectUrl);
    }).catch(() => {});
    return () => { active = false; if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [serverPhoto]);
  const lookup = report ? REPORT_PHOTOS : ITEM_PHOTOS;
  const demoPhoto = lookup.find(([pattern]) => pattern.test(`${row?.name || ''} ${row?.category || ''}`))?.[1];
  return (
    <div className={`relative isolate overflow-hidden bg-[#e9ded4] dark:bg-[#292523] ${className}`}>
      {uploaded ? (
        <img src={uploaded} alt={row?.name || 'Student uploaded item photo'} className="item-visual-image h-full w-full object-cover"/>
      ) : demoPhoto ? (
        <Image src={demoPhoto} alt={`Illustrative demo photograph for ${row?.name || 'campus item'}`} fill priority={priority} sizes="(max-width: 640px) 90vw, (max-width: 1024px) 45vw, 30vw" className="item-visual-image object-cover transition duration-500 group-hover:scale-105"/>
      ) : (
        <div className="grid h-full w-full place-items-center bg-[radial-gradient(circle_at_25%_25%,#e8c6b3_0,transparent_37%),radial-gradient(circle_at_85%_75%,#b6aaa0_0,transparent_37%),#e8ddd3] text-[#9b503e] dark:bg-[#292523] dark:text-[#d8896d]">
          {row?.category?.toLowerCase().includes('book') ? <BookOpen size={48}/> : <Package size={48}/>}
          <Sparkles className="absolute right-6 top-5 rotate-12" size={20}/>
        </div>
      )}
      {!uploaded && demoPhoto && <span className="absolute bottom-2 left-2 rounded-full bg-black/65 px-2.5 py-1 text-[10px] font-semibold text-white">Illustrative demo photo</span>}
    </div>
  );
}
