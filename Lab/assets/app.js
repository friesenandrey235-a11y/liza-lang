'use strict';
const $=s=>document.querySelector(s), all=s=>Array.from(document.querySelectorAll(s));
const titles=['Обход в ширину','Множества','Матрица и вектор'];
const leads=['Выбери стартовую вершину и проследи, как меняется очередь.','Меняй состав A и B. В середине диаграммы остаются общие элементы.','Измени элементы матрицы и вектора. Каждая строка даёт одну координату.'];
const letters='ABCDEF', names=xs=>xs.map(i=>letters[i]).join(' · ')||'∅';
let mode=0,edges=['AB','AC','BD','BE','CE','DF','EF'],start=0,index=0,sets=[[1,2,3,5],[3,4,5,6]],matrix=[1,2,3,4,5,6],answer;
function button(label,fn,active){
 const b=document.createElement('button');b.textContent=label;b.onclick=fn;
 if(active!==undefined)b.setAttribute('aria-pressed',active);
 return b;
}
function quiz(q,v){
 $('#question').textContent=q;answer=v;$('form input').value='';$('#grade').textContent='';
}
$('form').onsubmit=e=>{
 e.preventDefault();$('#grade').textContent=+$('form input').value===answer?'Верно!':'Попробуй ещё раз. Проследи вычисления выше.';
};
function graph(){
 const points=[[50,108],[125,40],[125,176],[213,40],[213,176],[285,108]];
 const grid=points.map(()=>Array(6).fill(0));
 let svg='';
 for(const edge of edges){
  const a=letters.indexOf(edge[0]),b=letters.indexOf(edge[1]);
  grid[a][b]=grid[b][a]=1;
  svg+='<line stroke="#a3a4ca" stroke-width="2.2" x1="'+points[a][0]+'" y1="'+points[a][1]+'" x2="'+points[b][0]+'" y2="'+points[b][1]+'"/>';
 }
 const steps=run('bfs',grid,start),s=steps[index];
 points.forEach(([x,y],i)=>{
  const color=i===s.vertex?'#5145cf':s.done.includes(i)?'#272949':s.waiting.includes(i)?'#9af0cc':'#fff';
  svg+='<g data-i="'+i+'"><circle cx="'+x+'" cy="'+y+'" r="23" fill="'+color+'" stroke="#7679a2"/><text x="'+x+'" y="'+(y+6)+'" fill="'+(s.done.includes(i)?'#fff':'#272949')+'">'+letters[i]+'</text></g>';
 });
 $('#graph svg').innerHTML=svg;
 all('g[data-i]').forEach(g=>g.onclick=()=>{start=+g.dataset.i;index=0;graph()});
 $('#start').selectedIndex=start;
 $('#step').textContent='ШАГ '+(index+1)+' ИЗ '+steps.length;
 $('#explain').textContent='Извлекаем '+letters[s.vertex]+'. '+(s.added.length?'Добавляем '+names(s.added)+' в очередь.':'Новых соседей нет.')+(s.waiting.length?'':' Обход завершён.');
 $('#queue').textContent='Очередь  [ '+(s.waiting.length?names(s.waiting):'')+' ]';
 $('#back').disabled=index===0;
 const end=index===steps.length-1;
 $('#next').textContent=end?'Сначала ↺':'Следующий шаг →';
 $('#next').onclick=()=>{index=end?0:index+1;graph()};
 $('#edges').textContent='';
 for(let a=0;a<6;a++)for(let b=a+1;b<6;b++){
  const key=letters[a]+letters[b];
  $('#edges').append(button(key,()=>{
   edges=edges.includes(key)?edges.filter(k=>k!==key):edges.concat(key);
   index=0;graph()
  },edges.includes(key)));
 }
 quiz('Сколько вершин недостижимо из '+letters[start]+'?',6-steps.length)
}
for(const c of letters)$('#start').add(new Option(c,c));
$('#start').onchange=e=>{start=e.target.selectedIndex;index=0;graph()};
$('#edit').onclick=()=>$('#edges').hidden=!$('#edges').hidden;
$('#back').onclick=()=>{index--;graph()};
function regions(){
 const groups=run('regions',...sets);
 $('#regions').textContent='';
 groups.forEach((group,k)=>{
  (group.length?group:['∅']).forEach((value,i)=>{
   const item=document.createElementNS('http://www.w3.org/2000/svg','text');
   item.setAttribute('x',[81,166,251][k]+(group.length>4?(i%2?12:-12):0));
   item.setAttribute('y',118+(group.length>4?Math.floor(i/2)-(Math.ceil(group.length/2)-1)/2:i-(group.length-1)/2)*25);
   item.textContent=value;$('#regions').append(item)
  })
 });
 $('#choices').textContent='';
 sets.forEach((set,k)=>{
  const div=document.createElement('div');$('#choices').append(letters[k],div);
  for(let n=1;n<=8;n++)div.append(button(n,()=>{
   sets[k]=set.includes(n)?set.filter(x=>x!==n):set.concat(n).sort();regions()
  },set.includes(n)));
 });
 $('#formula').textContent=['A ∖ B','A ∩ B','B ∖ A'].map((op,k)=>op+' = '+(groups[k].length?'{'+groups[k].join(', ')+'}':'∅')).join('   ·   ');
 quiz('Сколько элементов в объединении A ∪ B?',groups.reduce((n,g)=>n+g.length,0))
}
function product(){
 const grid=$('#grid');grid.textContent='';
 const cells=[0,1,2].map(()=>document.createElement('div'));
 grid.append(cells[0],'×',cells[1],'=',cells[2]);
 const compute=()=>{
  const ok=all('#grid input').every(i=>i.validity.valid);
  $('#save').disabled=!ok;$('form button').disabled=!ok;
  if(!ok){cells[2].textContent='?';$('#multiply').textContent='Нужны целые числа от −99 до 99.';return}
  matrix=all('#grid input').map(i=>+i.value);
  const [a,b,c,d,x,y]=matrix, result=run('product',[[a,b],[c,d]],[x,y]);
  cells[2].textContent='';$('#multiply').textContent='';
  result.forEach((r,i)=>{
   const o=document.createElement('output');o.textContent=r;cells[2].append(o);
   const line=document.createElement('div');line.textContent=matrix[2*i]+' × '+x+' + '+matrix[2*i+1]+' × '+y+' = '+r;$('#multiply').append(line)
  });
  quiz('Чему равна сумма координат результата?',result[0]+result[1])
 };
 matrix.forEach((v,i)=>{
  const input=document.createElement('input');
  Object.assign(input,{type:'number',min:-99,max:99,value:v,required:true,oninput:compute});
  input.setAttribute('aria-label',i<4?'Элемент матрицы '+(i+1):'Координата '+(i-3));cells[i<4?0:1].append(input)
 });compute()
}
function show(n){
 mode=n;$('main').hidden=false;$('aside').hidden=true;$('#history').textContent='Мои работы';
 $('#save').disabled=false;$('form button').disabled=false;$('#notice').textContent='';
 all('details').forEach(d=>d.open=false);
 all('nav button').forEach((b,i)=>b.classList.toggle('active',i===n));
 all('section').forEach((s,i)=>s.hidden=i!==n);
 $('#number').textContent='ЛАБОРАТОРНАЯ   /   0'+(n+1);
 $('h1').textContent=titles[n];$('#lead').textContent=leads[n];
 $('pre').textContent='fn '+source.split('fn ')[1+n].split('\n#')[0].trim();
 [graph,regions,product][n]();window.scrollTo(0,0)
}
all('nav button').forEach((b,n)=>b.onclick=()=>show(n));
function saved(){return JSON.parse(localStorage.getItem('lab1')||'[]')}
$('#save').onclick=()=>{
 try{
  localStorage.setItem('lab1',JSON.stringify([{mode,edges,start,index,sets,matrix,date:new Date().toLocaleString('ru')},...saved()].slice(0,40)));
  $('#notice').textContent='Сохранено в «Мои работы»'
 }catch(e){$('#notice').textContent='Хранилище недоступно'}
};
$('#history').onclick=()=>{
 if($('main').hidden){show(mode);return}
 $('main').hidden=true;$('aside').hidden=false;$('#history').textContent='Назад';
 $('#saved').textContent='';
 try{
  const list=saved();if(!list.length)$('#saved').textContent='Здесь появится первая сохранённая работа.';
  list.forEach(r=>$('#saved').append(button(titles[r.mode]+' · '+r.date,()=>{
   ({edges,start,index,sets,matrix}=r);show(r.mode)
  })))
 }catch(e){$('#saved').textContent='Не удалось открыть записи'}
};
show(0);
