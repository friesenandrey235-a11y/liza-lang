// The user chooses the executable explicitly. No project script is auto-discovered.
const vscode = require('vscode');
const {spawn} = require('node:child_process');
const path = require('node:path');

function activate(context) {
  if (!vscode.workspace.isTrusted) return;
  const configured = vscode.workspace.getConfiguration('liza').get('executable');
  if (configured && !path.isAbsolute(configured)) {
    vscode.window.showErrorMessage('Liza: укажите абсолютный путь к liza-cli');
    return;
  }
  const executable = configured || (process.platform === 'win32' ? 'python' : 'python3');
  const prefix = configured ? [] : ['-I', path.join(__dirname, 'runtime', 'launch.py')];
  for (const mode of ['run', 'explain', 'check', 'routes', 'test', 'serve']) {
    context.subscriptions.push(vscode.commands.registerCommand('liza.' + mode, async () => {
      const doc = vscode.window.activeTextEditor?.document;
      if (!doc || doc.languageId !== 'liza' || doc.uri.scheme !== 'file') {
        return vscode.window.showInformationMessage('Откройте локальный файл .liza');
      }
      if (doc.isDirty && !(await doc.save())) return;
      const cwd = path.dirname(doc.fileName);
      const args = mode === 'explain' ? ['run', doc.fileName, '--explain'] : [mode, doc.fileName];
      if (mode === 'test' && path.basename(doc.fileName) === 'http_tests.liza') {
        args.push('--app', path.join(cwd, 'main.liza'));
      }
      if (mode === 'serve') args.push('--db', path.join(cwd, 'liza-demo.sqlite3'));
      const task = new vscode.Task({type:'liza', mode}, vscode.TaskScope.Workspace,
        mode, 'Liza', new vscode.ProcessExecution(executable, [...prefix, ...args], {cwd: vscode.workspace.workspaceFolders?.length ? cwd : require('node:os').homedir()}));
      return vscode.tasks.executeTask(task);
    }));
  }
  const child = spawn(executable, [...prefix, 'lsp'], {stdio: ['pipe', 'pipe', 'inherit']});
  const diagnostics = vscode.languages.createDiagnosticCollection('liza');
  const pending = new Map();
  let serial = 0;
  let data = Buffer.alloc(0);

  function stop() {
    for (const resolve of pending.values()) resolve([]);
    pending.clear();
    diagnostics.clear();
  }
  child.once('error', error => vscode.window.showErrorMessage(error.message));
  child.once('close', stop);
  child.stdin.on('error', stop);
  function send(method, params, id) {
    const payload = JSON.stringify({jsonrpc: '2.0', method, params, id});
    child.stdin.write('Content-Length: ' + Buffer.byteLength(payload) + '\r\n\r\n' + payload);
  }
  function request(method, params) {
    if (!child.stdin.writable) return Promise.resolve([]);
    return new Promise(resolve => {
      pending.set(++serial, resolve);
      send(method, params, serial);
    });
  }
  child.stdout.on('data', chunk => {
    data = Buffer.concat([data, chunk]);
    for (;;) {
      const end = data.indexOf('\r\n\r\n');
      if (end === -1) return;
      const size = Number(data.toString('ascii', 0, end).split(':')[1]);
      if (!Number.isSafeInteger(size) || size <= 0) { child.kill(); return; }
      if (data.length < end + 4 + size) return;
      const msg = JSON.parse(data.toString('utf8', end + 4, end + 4 + size));
      data = data.subarray(end + 4 + size);
      if (msg.method === 'textDocument/publishDiagnostics') {
        diagnostics.set(vscode.Uri.parse(msg.params.uri), msg.params.diagnostics.map(item => {
          const p = item.range.start;
          return new vscode.Diagnostic(new vscode.Range(p.line, p.character, p.line, p.character), item.message);
        }));
      } else if (pending.has(msg.id)) {
        pending.get(msg.id)(msg.result || []);
        pending.delete(msg.id);
      }
    }
  });
  const eligible = doc => doc.languageId === 'liza' && doc.uri.scheme === 'file';
  const info = doc => ({uri: doc.uri.toString(), version: doc.version});
  function open(doc) {
    if (eligible(doc)) send('textDocument/didOpen', {textDocument: {...info(doc), languageId:'liza', text:doc.getText()}});
  }
  context.subscriptions.push(diagnostics, {dispose: () => child.kill()});
  request('initialize', {processId: process.pid, rootUri: null, capabilities:{}}).then(() => {
    if (!child.stdin.writable) return;
    send('initialized', {});
    vscode.workspace.textDocuments.forEach(open);
    context.subscriptions.push(
      vscode.workspace.onDidOpenTextDocument(open),
      vscode.workspace.onDidChangeTextDocument(({document}) => {
        if (eligible(document)) send('textDocument/didChange', {textDocument:info(document), contentChanges:[{text:document.getText()}]});
      }),
      vscode.workspace.onDidCloseTextDocument(doc => {
        if (eligible(doc)) send('textDocument/didClose', {textDocument:info(doc)});
      }),
      vscode.languages.registerDefinitionProvider({language:'liza', scheme:'file'}, {
        async provideDefinition(doc, position) {
          const result = await request('textDocument/definition', {textDocument:info(doc), position});
          if (!result.uri) return undefined;
          const p = result.range.start;
          return new vscode.Location(vscode.Uri.parse(result.uri), new vscode.Position(p.line, p.character));
        }
      }),
      vscode.languages.registerCompletionItemProvider({language:'liza', scheme:'file'}, {
        async provideCompletionItems(doc, position) {
          const items = await request('textDocument/completion', {textDocument:info(doc), position});
          return items.map(x => {
            const item = new vscode.CompletionItem(x.label, x.kind === 3 ? vscode.CompletionItemKind.Function : vscode.CompletionItemKind.Keyword);
            item.detail = x.detail;
            return item;
          });
        }
      })
    );
  });
}
module.exports = {activate};
