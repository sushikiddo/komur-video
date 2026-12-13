const honey='#c78950';
function bear(id,x,y,s){
 return group(x,y,s,oval(-67,-63,34,36,honey)+oval(67,-63,34,36,honey)+oval(-67,-63,21,22,'#955431')+oval(67,-63,21,22,'#955431')+
 oval(-85,101,33,61,honey)+oval(85,101,33,61,honey)+oval(0,116,86,89,honey)+oval(0,120,54,62,'#eeb477')+
 oval(-62,188,47,47,honey)+oval(62,188,47,47,honey)+oval(-62,190,30,32,'#9a5c3d')+oval(62,190,30,32,'#9a5c3d')+
 oval(0,-4,95,83,honey)+path('M-68 -55Q-93 -10 -62 35L-8 73Q-104 68 -93 -18Z','url(#hatch)','none')+
 oval(-39,-14,10,12,ink)+oval(-41,-17,3,3,cream,'none')+path('M30 -22L46 -6M30 -6L46 -22','none',ink,3)+
 oval(0,24,43,33,'#ffe2ae')+oval(0,12,14,9,ink)+path('M0 21V32Q-9 43 -19 34M0 32Q12 42 19 33M0 -83V-36M-5 -67H5M-5 -58H5M-5 -48H5')+
 path('M-49 76Q-55 43 0 76Q57 46 48 82Q57 113 0 87Q-58 119 -49 76',red)+oval(0,80,12,11,red)+oval(0,131,14,15,red),id)
}
shot('mom',0,7,room()+portrait('worry',318,335,1.64,'mom',blue,'sad')+oval(364,374,5,8,'#fef3d9','none').replace('<ellipse','<ellipse id="tear"')+
group(153,569,.8,bear('small',0,0,1.1)+path('M-208 52L42 81L109 650H-209Z','#956442')+path('M42 81L236 34L333 637H109Z','#c48756'),'box'));
tl.to('#box',{y:265,rotation:-9,duration:2.5,ease:'sine.inOut'},.08).to('#worry',{rotation:8,svgOrigin:'0 84',duration:1.5},.86).fromTo('#tear',{opacity:0},{opacity:.9,y:60,duration:1.15},1.94);
shot('table',7,19,room()+desk+oval(265,777,228,40,'#764739','none')+bear('toy',270,332,1.9)+group(270,576,1,
path('M420 4L218 -20L74 -17Q-19 -45 -10 -3L65 23L35 51Q24 92 95 98L209 75L444 82Z',skin)+path('M191 -37L182 97L422 135V-30Z',blue),'finger'));
tl.from('#toy',{y:-273,duration:.74,ease:'back.out(1.35)'},T(7)).from('#finger',{x:400,duration:.69},T(14)-.32)
.to('#toy',{x:5,repeat:7,yoyo:true,duration:.074},T(17));
shot('power',19,24,bg('url(#paper)')+group(267,414,1.5,oval(0,0,194,220,honey)+box(-100,-95,200,190,'#513a34',18)+
repeat(2,i=>box(-85,-76+i*85,170,69,'#281f24',11)+group(0,-42+85*i,1,box(-74,-28,150,56,blue,6)+box(25,-28,51,56,'#dfac58',5)+path('M40 0H62M51 -11V11','none',ink,4),'pil'+i))+
box(-113,-109,226,218,'#936342',16).replace('<rect','<rect id="cover"')));
tl.to('#cover',{y:490,duration:.6},T(19)+.3).from('#pil0',{x:-356,duration:.45},T(22)-.45).from('#pil1',{x:320,duration:.46},T(22)+.06).to('#cover',{y:0,duration:.37},T(23)+.28);
shot('voice',24,29,bg('url(#paper)')+bear('talk',270,347,1.77)+repeat(3,i=>group(267,378,1+i*.14,path('M128 -64Q164 0 124 58M-128 -64Q-164 0 -124 58','none',red,6),'wave'+i)));
for(let i=0;i<3;i++)tl.fromTo('#wave'+i,{opacity:0,scale:.86},{opacity:1,scale:1.29,repeat:2,yoyo:true,duration:.4},T(24)+i*.2);
shot('child',29,33,room()+portrait('little',268,371,1.12,'boy','#df9f39','smile')+group(268,545,1,repeat(3,i=>oval(0,56*i,8,8,cream))+path('M-122 -6L-177 -166M122 -6L177 -166','none','#dea039',69)+oval(177,-173,29,33,skin)+oval(-177,-173,29,33,skin),'arms'));
tl.from('#arms',{scaleY:.3,duration:.45,ease:'back.out(1.4)'},T(29)).to('#little',{rotation:-10,svgOrigin:'0 69',duration:.8},T(30));
shot('son',33,34,bg('url(#paper)')+portrait('shock',265,413,2.14,'boy','#a65935','plain'));
tl.from('#shock',{y:21,duration:.48},T(33));
shot('hug',34,W.length,room()+portrait('smile',298,334,1.69,'mom',blue,'smile')+
group(242,566,1,bear('hugtoy',0,0,1.17)+group(104,139,1,path('M140 78L12 14','none',blue,89)+oval(-21,-1,54,38,skin)+path('M-63 -10L-24 5M-56 5L-31 16'),'hand'),'hugged'));
tl.from('#hugged',{y:456,rotation:22,duration:1.31},T(34)).to('#hand',{x:-66,y:9,duration:.44,yoyo:true,repeat:1},T(38))
.to('#hugged',{y:-94,x:-46,rotation:-12,svgOrigin:'0 110',duration:2.36,ease:'sine.inOut'},T(41))
.to('#smile',{rotation:-23,svgOrigin:'0 90',duration:2},T(41)+.36)
.to('#smile .blink',{scaleY:.06,duration:.4,transformOrigin:'50% 50%'},T(46));
captions([0,3,5,7,11,14,17,19,22,24,26,29,30,33,34,36,38,41,44,46,49],[5,29,30,33,49]);