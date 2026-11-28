import './globals.css';
import './design.css';
import type {Metadata} from 'next';
import {JetBrains_Mono,Montserrat,Poppins} from 'next/font/google';
const jetBrains=JetBrains_Mono({subsets:['latin'],display:'swap',variable:'--font-campus-mono'});
const montserrat=Montserrat({subsets:['latin'],display:'swap',variable:'--font-campus-display'});
const poppins=Poppins({subsets:['latin'],weight:['400','500','600','700'],display:'swap',variable:'--font-campus-body'});
export const metadata:Metadata={title:'CampusLoop — Share. Find. Learn.',description:'Borrow, recover, and learn together at Bennett University.'};
export default function RootLayout({children}:{children:React.ReactNode}){return <html lang="en" className={`dark ${jetBrains.variable} ${montserrat.variable} ${poppins.variable}`} suppressHydrationWarning><body>{children}</body></html>}
