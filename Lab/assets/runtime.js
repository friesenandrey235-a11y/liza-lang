// Только внутренний байткод lessons.liza. Внешний код приложение не принимает.
function run(name,...vars){
 const code=lessons[name],stack=[];
 let pc=0;
 const pop=()=>stack.pop(),push=x=>stack.push(x);
 for(let n=0;n<50000;n++){
  const [op,a]=code[pc++];
  switch(op){
   case 'LOAD':push(vars[a]);break;
   case 'STORE':case 'DECLARE':vars[a]=pop();break;
   case 'CONST':push(a);break;
   case 'BOOL':push(Boolean(pop()));break;
   case 'IF_FALSE':if(!pop())pc=a;break;
   case 'KEEP_FALSE':if(stack[stack.length-1]===false)pc=a;else pop();break;
   case 'JUMP':pc=a;break;
   case 'LIST':push(stack.splice(stack.length-a));break;
   case 'OBJECT':{const obj={};for(let i=a.length-1;i>=0;i--)obj[a[i]]=pop();push(obj);break}
   case 'CALL':{const args=stack.splice(stack.length-a[1]);push(a[0]==='len'?args[0].length:args[0].slice(args[1],args[2]));break}
   case 'INDEX':{const key=pop();push(pop()[key]);break}
   case 'BINARY':{
    const y=pop(),x=pop();
    switch(a){
     case '+':push(Array.isArray(x)?x.concat(y):x+y);break;
     case '*':push(x*y);break;
     case '<':push(x<y);break;
     case '==':push(x===y);break;
     case '∈':push(y.includes(x));break;
     case '∉':push(!y.includes(x));break;
     default:throw Error(a)
    }break
   }
   case 'RETURN':return pop();
   default:throw Error(op)
  }
 }
 throw Error('Лимит инструкций');
}
