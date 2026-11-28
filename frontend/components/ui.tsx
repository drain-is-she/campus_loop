import {Slot} from '@radix-ui/react-slot';
import {cva,type VariantProps} from 'class-variance-authority';
import {twMerge} from 'tailwind-merge';
import clsx from 'clsx';
import React from 'react';
export function cn(...classes:any[]){return twMerge(clsx(classes))}
const styles=cva('btn',{variants:{variant:{primary:'btn-primary',secondary:'btn-secondary',ghost:'btn-ghost'}},defaultVariants:{variant:'primary'}});
export function Button({variant,asChild=false,className,...props}:React.ButtonHTMLAttributes<HTMLButtonElement>&VariantProps<typeof styles>&{asChild?:boolean}){const C:any=asChild?Slot:'button';return <C className={cn(styles({variant}),className)} {...props}/>}
export function Card({className,...props}:React.HTMLAttributes<HTMLDivElement>){return <div className={cn('card',className)} {...props}/>}
export function Field({label,name,required=false,children}:{label:string,name:string,required?:boolean,children:React.ReactNode}){return <div><label className="label" htmlFor={name}>{label}{required?' *':''}</label>{children}</div>}
