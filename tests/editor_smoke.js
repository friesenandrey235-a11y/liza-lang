// Минимальный макет API редактора. Расширение запускает реальный liza-cli lsp.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const Module = require('node:module');
const root = path.resolve(__dirname, '..');
const file = path.join(root, 'liza/templates/api/main.liza');
const text = fs.readFileSync(file, 'utf8');
const doc = {languageId: 'liza', version: 1, fileName: file,
  uri: {scheme:'file', toString:()=>pathToFileURL(file).href}, getText: () => text};
const commands = {};
let definition, complete;
const ctx = {subscriptions: []};
const noop = () => ({dispose() {}});
let ready;
const initialized = new Promise(resolve => {ready = resolve;});
const api = {
  workspace: {isTrusted:true, getConfiguration:()=>({get:()=>path.join(root,'liza-cli')}),
    textDocuments:[doc], onDidOpenTextDocument:noop, onDidCloseTextDocument:noop,
    onDidChangeTextDocument:noop},
  Uri: {parse:x=>new URL(x)},
  window: {activeTextEditor: {document:doc}},
  commands:{registerCommand(key,fn){commands[key]=fn;return noop();}},
  languages:{
    createDiagnosticCollection:()=>({set(){},clear(){},dispose(){}}),
    registerDefinitionProvider(filter,p){definition=p;return noop();},
    registerCompletionItemProvider(filter,p){complete=p;ready();return noop();}
  },
  CompletionItemKind:{Function:3,Keyword:14},
  CompletionItem: class {constructor(label){this.label=label;}},
  Location: class {constructor(uri,position){this.uri=uri;this.position=position;}},
  Position: class {constructor(line,character){Object.assign(this,{line,character});}},
  TaskScope:{Workspace:1},tasks:{executeTask:task=>task},
  ProcessExecution: class {constructor(exe,args){this.args=args;}},
  Task: class {constructor(def,scope,name,source,exec){this.args=exec.args;}}
};
const load = Module._load;
Module._load = function(id,...args){return id === 'vscode' ? api : load.call(this,id,...args);};
const extension = require('../editors/liza-language/extension.js');
Module._load = load;
async function run() {
  const timer = setTimeout(()=>{console.error("LSP timeout");process.exit(1);},5000);
  try {
    extension.activate(ctx);
    await initialized;
    const lines = text.split('\n');
    const line=lines.findIndex(s=>s.includes('show_task'));
    const pos={line,character:lines[line].indexOf('show_task')};
    const target=await definition.provideDefinition(doc,pos);
    assert.ok(target.uri.pathname.endsWith('/controllers.liza'));
    const suggestions=await complete.provideCompletionItems(doc,pos);
    assert.ok(suggestions.some(item=>item.label==='show_task'));
    assert.ok(suggestions.some(item=>item.label==='json_check' && item.detail.includes('schema')));
    assert.deepEqual((await commands['liza.explain']()).args,['run',file,'--explain']);
    assert.deepEqual((await commands['liza.run']()).args,['run',file]);
    assert.deepEqual((await commands['liza.routes']()).args,['routes',file]);
    const serve=await commands['liza.serve']();
    assert.deepEqual(serve.args.slice(0,3),['serve',file,'--db']);
    doc.fileName=path.join(path.dirname(file),'http_tests.liza');
    assert.deepEqual((await commands['liza.test']()).args,['test',doc.fileName,'--app',file]);
    console.log('OK: VS Code adapter + LSP + command arguments');
  } finally {
    ctx.subscriptions.forEach(s=>s.dispose());
    clearTimeout(timer);
  }
}
run().catch(e=>{console.error(e);process.exitCode=1;});
