function clock(x,y,s,id){
return group(x,y,s,oval(0,0,167,167,blue)+oval(0,0,153,153,cream)+repeat(60,j=>`<g transform="rotate(${6*j})">${path('M0 -140V'+(j%5?-133:-123),'none',ink,j%5?1:4)}</g>`)+
path('M0 0V-112','none',red,7).replace('<path','<path id="'+id+'min"')+path('M0 0V84','none',ink,10).replace('<path','<path id="'+id+'hr"')+oval(0,0,11,11,ink),id)}
function office(){
return bg('#e8dfc9')+box(26,75,488,353,'url(#sky)')+repeat(9,j=>box(27+54*j,245+j*37%89,54,240,'#728383',0,'none')+repeat(3,n=>box(40+54*j,345+27*n,17,10,'#f7cb77',0,'none')))+box(0,428,540,180,'#d0a477')+repeat(8,i=>box(25,81+i*18,490,10,'#fff2db',0,'none'))+path('M269 81V428','none',cream,12)}
const tie=path('M246 508L270 529L295 508L272 476Z M270 527L245 658L265 706L294 656Z',red);
function clip(j){
 return path('M-6 2V-19C-6 -30 12 -30 12 -19V16C12 33 -13 33 -13 16V-12C-13 -22 2 -22 2 -12V13','none',ink,6)+path('M-6 2V-19C-6 -30 12 -30 12 -19V16C12 33 -13 33 -13 16V-12C-13 -22 2 -22 2 -12V13','none',[cream,'#df7756','#75b6aa','#ffbd57'][j%4],3.4)
}
function jar(id,x,y,s,items){
return group(x,y,s,path('M-105 -183V-120Q-153 -99 -153 -61V157Q-153 194 -113 194H113Q153 194 153 157V-61Q153 -99 105 -120V-183Z','#e3ebd8','#466366',5)+
oval(0,166,138,19,'#b2c4b6','none')+items+
path('M-129 -42V105M-129 124V138M123 -45V12','none','#fffeed',11)+box(-117,-185,234,31,'#b6d9ca',14,'#446569')+oval(0,-179,114,12,'#78a199','#446569'),id)}
shot('wall',0,7,bg('url(#paper)')+clock(270,370,1.28,'time')+text(206,357,26,'18:00','#674e44').replace('<text','<text id="hour"'));
tl.to('#timemin',{svgOrigin:'0 0',rotation:60,duration:1.16,ease:'power2.inOut'},.31).to('#timehr',{svgOrigin:'0 0',rotation:5,duration:1.16},.31).set('#hour',{textContent:'18:10'},1.46);
shot('boss',7,13,office()+portrait('bossFace',266,319,1.41,'boss','#425e68','plain')+tie+desk+group(157,616,1,box(-110,-81,212,120,'#faf1d6')+repeat(4,i=>path('M-86 '+(-53+i*20)+'h137'))+path('M160 0H42L17 7L42 14H160Z','#e0993f'),'timesheet'));
tl.to('#bossFace',{rotation:-9,svgOrigin:'0 90',duration:.7},T(7)).to('#timesheet',{x:-352,rotation:-18,duration:.74},T(10));
const pile=repeat(48,j=>group((j%8-3.5)*27+(j*17%7)-3,145-Math.floor(j/8)*32,.92,clip(j),'pin'+j));
shot('count',13,37,office()+desk+oval(263,684,214,39,'#854a39','none')+jar('glass',269,481,1.04,pile)+group(270,211,.81,box(-91,-46,182,86,'#fff4d5',14)+text(0,13,38,'0').replace('<text','<text id="number"'),'counter'));
tl.from('#glass',{x:-505,duration:.79,ease:'back.out(1.2)'},T(15)-.26);
for(let j=0;j<48;j++){
const at=j===0?T(23):T(26)+(j-1)*.056;
tl.fromTo('#pin'+j,{x:-(j%8-3.5)*27,y:-448,svgOrigin:"0 0",rotation:-110,opacity:0},{x:0,y:0,rotation:j*79%180,opacity:1,ease:'power2.in',duration:.49},at)
.set('#number',{textContent:String(j+1)},at+.47)}
tl.to('#glass',{x:507,duration:.65,ease:'power2.in'},T(34)+.66);
shot('why',37,40,office()+portrait('whyFace',264,359,1.84,'boss','#425e68','plain')+desk+jar('smallJar',139,641,.55,repeat(40,j=>group(j%8*29-100,143-Math.floor(j/8)*33,1,clip(j)))));
tl.from('#smallJar',{x:-255,duration:.33},T(37)).to('#whyFace',{rotation:10,y:48,duration:.78,svgOrigin:'0 90'},T(37));
shot('result',40,W.length,bg('url(#paper)')+text(270,213,30,'48 × 10 dakika')+
repeat(48,i=>`<g transform="translate(270 360) rotate(${7.5*i})">${group(0,-111,.45,clip(i),'ring'+i)}</g>`)+
group(270,360,.75,text(0,4,104,'8',red)+text(0,58,33,'SAAT'),'resultNum')+group(270,414,.66,box(-148,-43,296,85,blue,43)+text(0,9,28,'1 İŞ GÜNÜ',cream),'work'));
for(let i=0;i<48;i++)tl.from('#ring'+i,{scale:.01,y:180,duration:.34,ease:'back.out(1.3)'},T(40)+i*.021);
tl.to('#resultNum',{y:-38,duration:.35},T(43));
tl.from('#resultNum',{scale:.01,duration:.55,ease:'back.out(1.45)'},T(40)).from('#work',{y:12,opacity:0,duration:.55,ease:'back.out(1.4)'},T(45));
captions([0,4,7,10,13,15,17,20,23,26,30,34,37,40,42,45,48],[4,37,40,48]);