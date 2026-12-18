import type { Obj } from './ui';

// Static tables used by main.ts: field limits, route titles, nav colours and the built-in food list.
export const metricLabels:Obj={rhr:['Resting heart rate','bpm',20,200],hrv:['HRV (RMSSD)','ms',1,500],steps:['Steps','',0,200000],active_kcal:['Active energy','kcal',0,20000],weight:['Weight','kg',20,400],spo2:['SpO₂','%',50,100],respiratory_rate:['Breathing rate','/min',3,60],temperature:['Skin temperature','°C',20,45],vo2max:['VO₂ max','ml/kg/min',5,100],systolic:['Systolic pressure','mmHg',60,260],diastolic:['Diastolic pressure','mmHg',30,160]};
export const labLabels:Obj={albumin:['Albumin','g/L',100],creatinine:['Creatinine','µmol/L',3000],glucose:['Glucose','mmol/L',60],crp:['CRP','mg/L',1000],lymphocytes:['Lymphocytes','%',100],mcv:['MCV','fL',200],rdw:['RDW','%',60],alp:['ALP','U/L',3000],wbc:['White blood cells','10⁹/L',300]};
export const navColor:Obj={today:'var(--orange)',journal:'#c8a64b',fitness:'var(--coral)',biology:'var(--pink)',protocols:'var(--green)',health:'var(--coral)',nutrition:'var(--green)',workouts:'var(--pink)',coach:'var(--purple)'};
export const BEVEL=['today','journal','fitness','biology','protocols','strain','recovery','sleep'];
export const titleMap:Obj={journal:['Habits in context.','Journal'],fitness:['Training load and cardio.','Fitness'],biology:['Biological age.','Biology'],protocols:['Your week against the book.','Protocols'],strain:['Strain','Strain'],recovery:['Recovery','Recovery'],sleep:['Sleep','Sleep'],today:['Your health, in context.','Today'],health:['Every measurement has its context.','Health'],nutrition:['Good food. Good feeling.','Nutrition'],workouts:['Movement that suits you.','Training'],coach:['Ask. Get to know yourself.','Demel AI'],settings:['Everything your way.','Settings']};
export const foodBasics:Obj[]=[
 {name:'Rolled oats',calories:370,protein:13,carbs:60,fat:7,fiber:10,grams:100},
 {name:'Greek yogurt 0%',calories:59,protein:10,carbs:3.6,fat:.4,fiber:0,grams:100},
 {name:'Banana',calories:89,protein:1.1,carbs:23,fat:.3,fiber:2.6,grams:100},
 {name:'Eggs',calories:143,protein:12.6,carbs:.7,fat:9.5,fiber:0,grams:100},
 {name:'Chicken breast, cooked',calories:165,protein:31,carbs:0,fat:3.6,fiber:0,grams:100},
 {name:'Rice, cooked',calories:130,protein:2.7,carbs:28,fat:.3,fiber:.4,grams:100},
 {name:'Salmon, cooked',calories:206,protein:22,carbs:0,fat:12,fiber:0,grams:100},
 {name:'Apple',calories:52,protein:.3,carbs:14,fat:.2,fiber:2.4,grams:100},
 {name:'Olive oil',calories:884,protein:0,carbs:0,fat:100,fiber:0,grams:100},
 {name:'Broccoli',calories:34,protein:2.8,carbs:6.6,fat:.4,fiber:2.6,grams:100}
];
