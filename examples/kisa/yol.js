function buildings(){
return repeat(8,i=>group(i*182,168-i%3*30,1,box(0,0,181,563,['#dd9c72','#c88060','#e6c592','#779d99'][i%4])+
path('M-4 16L85 -46L183 14Z','#764441')+repeat(6,n=>group(22+n%2*78,46+117*Math.floor(n/2),1,box(0,0,52,80,'#624d46',4)+box(5,5,42,69,'#ffda87')+path('M26 5V75M4 38H49')))+box(46,401,84,162,blue,8)+oval(110,483,4,4,cream)))}
function street(){
return bg('url(#sky)')+oval(410,110,76,76,'#fff1c1','none')+
buildings()+box(-10,693,570,287,'#b9917d')+
repeat(5,i=>path('M0 '+(707+i*55)+'H540','none','#885b4b',1))}
function lamp(x,y){
return group(x,y,1,path('M0 0V538','none','#453733',10)+box(-20,525,40,25,ink)+oval(0,0,135,136,'url(#sun)','none')+
path('M-39 -69L-25 2H25L39 -69Z','#ffed9e')+path('M-47 -69L0 -109L47 -69Z','#464142')+path('M0 -70V-2M0 -103V-120'))}
function walker(id,x,y,kind,coat){
 const leg=path('M-19 0L-16 153L13 153L19 0',ink)+path('M-14 146L15 146Q60 156 36 166H-17Z',cream);
 return group(x,y,.87,
 group(-16,128,1,leg,id+'back')+group(19,128,1,leg,id+'front')+
 path('M-39 -17L-66 146L71 146L45 -15Z',coat)+
 group(0,-55,.62,face(id+'head',kind))+
 group(-23,7,1,path('M0 0L-6 118','none',coat,30)+oval(-6,127,11,15,skin),id+'arm')+
 path('M-42 -5L35 4','none',kind==='boy'?red:'#694939',18),id)}
function walk(id,start,stop){
const cycles=Math.ceil((stop-start)/.42);
for(const [part,angle] of [['front',23],['back',-23],['arm',-22]]){
tl.fromTo('#'+id+part,{rotation:angle,svgOrigin:'0 0'},{rotation:-angle,svgOrigin:'0 0',duration:.42,repeat:cycles-1,yoyo:true,ease:'sine.inOut'},start)}
tl.to('#'+id,{y:-6,repeat:cycles*2-1,yoyo:true,duration:.21},start)}
shot('walk',0,10,bg('url(#sky)')+oval(391,108,76,76,cream,'none')+group(0,0,1,buildings()+lamp(331,179)+lamp(1059,179),'street')+box(0,697,540,263,'#bf9577')+
group(0,0,1,walker('her',70,453,'girl',red)+walker('him',214,453,'boy',blue),'pair')+
group(425,715,.75,path('M-16 -33Q-90 -41 -81 -111L-52 -85L-12 -112L-4 -66Q62 -41 25 0H-57Z','#252134')+oval(-63,-62,5,6,'#e3bd61','none')+oval(-33,-62,5,6,'#e3bd61','none')+path('M24 -10Q91 3 76 -73','none','#252134',12),'cat'));
walk('her',0,5);walk('him',.12,5);
tl.to('#street',{x:-728,duration:T(10),ease:'none'},0).to('#pair',{x:156,duration:T(10),ease:'none'},0)
.to('#cat',{x:-635,duration:3.44,ease:'none'},0);
shot('look',10,16,street()+portrait('question',245,360,1.86,'boy',blue,'plain')+
path('M0 661L98 598Q260 660 414 598L539 661V960H0Z',blue));
tl.to('#question',{rotation:-14,svgOrigin:'0 79',duration:.84},T(10)).to('#question',{rotation:5,svgOrigin:'0 79',duration:.52},T(12));
shot('answer',16,28,street()+lamp(425,151)+portrait('laugh',270,352,1.77,'girl',red,'smile')+
group(441,510,1,path('M-3 200L-25 -4','none',ink,80)+path('M-3 200L-25 -4','none',red,76)+oval(-29,-26,27,40,skin)+path('M-51 -38L-67 -73L-54 -80L-29 -52Z',skin),'wave'));
tl.from('#wave',{y:545,duration:.43},T(16)).to('#wave',{x:-53,y:-57,duration:.37},T(16)+.38)
.to('#wave',{y:545,duration:.62},T(17))
.to('#laugh',{rotation:-11,svgOrigin:'0 79',duration:.65},T(16)).to('#laugh',{rotation:8,svgOrigin:'0 79',duration:1.33},T(19))
.to('#laugh',{rotation:-7,svgOrigin:'0 79',duration:1.63},T(23));
shot('metro',28,34,bg('url(#night)')+
group(0,335,1,box(-2600,-107,3042,359,'#dfc9a3',49)+box(-2600,-71,3041,203,blue,25)+
repeat(17,i=>box(245-168*i,-49,138,149,'#ffdf91',18))+box(-2600,162,3025,15,red)+
oval(401,190,16,16,'#f55045','none')+oval(419,189,44,44,'url(#sun)','none'),'train')+
box(0,585,540,375,'#c5ae92')+box(0,601,540,12,'#efae46')+
group(210,216,1,oval(0,0,64,64,'#d65037')+text(0,25,69,'M',cream)));
tl.fromTo('#train',{x:1790},{x:-550,duration:2.26,ease:'power1.in'},T(28));
shot('nightwalk',34,W.length,bg('url(#night)')+repeat(9,j=>oval((j*187)%533,63+j*13,2,2,cream,'none'))+
group(0,176,.8,buildings()+box(0,553,1340,510,'#846a6a')+lamp(154,130)+lamp(853,130),'nightstreet')+
group(0,0,1,walker('listen',159,470,'girl',red)+walker('tell',299,470,'boy',blue),'both'));
walk('listen',T(34),end);walk('tell',T(34)+.12,end);
tl.to('#nightstreet',{x:-375,duration:end-T(34),ease:'none'},T(34))
.to('#both',{x:59,duration:end-T(34),ease:'none'},T(34))
.to('#listenhead',{rotation:14,svgOrigin:'0 80',duration:1.1},T(35))
.to('#tellhead',{rotation:-9,svgOrigin:'0 80',duration:.88},T(38));
captions([0,2,4,7,10,12,16,17,19,23,25,28,31,34,36,38,40],[4,12,25,40]);