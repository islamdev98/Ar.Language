const vscode = require('vscode'), cp = require('child_process'), path = require('path'), fs = require('fs');
let py, frozen, terminal, meta = { keywords: {}, attrs: {}, modules: {}, builtins: {} };
const WORD = /[\p{L}_][\p{L}\p{M}\p{N}_]*/u;

function exec(cmd, args, input, root) {
  return new Promise((res, rej) => {
    const c = cp.execFile(cmd, args, { env: env(root), encoding: 'utf8', timeout: 15000, maxBuffer: 1e7 },
      (e, out, err) => e ? rej(new Error(err || e.message)) : res(out));
    c.stdin.on('error', () => {});
    c.stdin.end(input || '');
  });
}
const env = root => ({ ...process.env, PYTHONPATH: root, PYTHONUTF8: '1', PYTHONDONTWRITEBYTECODE: '1' });

async function findPython() {
  const set = vscode.workspace.getConfiguration('arlang').get('pythonPath');
  for (const c of set ? [set] : ['python', 'python3', 'py']) {
    try { await exec(c, ['-c', 'import sys; assert sys.version_info >= (3, 10)']); return c; } catch {}
  }
}

async function activate(ctx) {
  const root = ctx.asAbsolutePath('python'), bridge = path.join(root, 'bridge.py');
  const diags = vscode.languages.createDiagnosticCollection('ar');
  const status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right);
  const exe = ctx.asAbsolutePath(path.join('bin', 'ar', 'ar.exe'));
  status.command = 'arlang.run'; status.text = '$(play) شغّل ar';
  ctx.subscriptions.push(diags, status);
  const showStatus = e => e && e.document.languageId === 'ar' ? status.show() : status.hide();

  async function load() {
    frozen = process.platform === 'win32' && fs.existsSync(exe) && !vscode.workspace.getConfiguration('arlang').get('pythonPath');
    py = frozen ? exe : await findPython();
    if (!py) return vscode.window.showErrorMessage('محتاج Python 3.10 أو أحدث. ثبّته أو حدّد المسار في إعداد arlang.pythonPath.');
    try { meta = JSON.parse(await exec(py, [frozen ? 'bridge' : bridge, 'meta'], '', root)); }
    catch (e) { vscode.window.showErrorMessage('ar: ' + e.message); }
  }

  const timers = new Map();
  async function check(doc) {
    if (doc.languageId !== 'ar' || !py) return;
    const version = doc.version;
    try {
      const list = JSON.parse(await exec(py, [frozen ? 'bridge' : bridge, 'check', doc.fileName], doc.getText(), root));
      if (doc.isClosed || doc.version !== version) return;
      diags.set(doc.uri, list.map(d => {
        const l = Math.max(0, d.line - 1), c = Math.max(0, d.col - 1);
        let r = new vscode.Range(l, c, Math.max(l, (d.endLine || d.line) - 1), d.endCol ? d.endCol - 1 : c + 1);
        r = doc.validateRange(doc.getWordRangeAtPosition(r.start, WORD) || r);
        const x = new vscode.Diagnostic(r, d.message + (d.hint ? '\nاقتراح: ' + d.hint : ''),
          d.severity === 'error' ? 0 : d.severity === 'warning' ? 1 : 2);
        x.code = d.code; x.source = 'ar';
        return x;
      }));
    } catch (e) { console.error(e); }
  }
  const later = doc => { clearTimeout(timers.get(doc)); timers.set(doc, setTimeout(() => check(doc), 400)); };

  async function cli(command, uri) {
    const doc = uri ? await vscode.workspace.openTextDocument(uri) : vscode.window.activeTextEditor?.document;
    if (!doc || (doc.languageId !== 'ar' && !doc.fileName.endsWith('.arbc'))) return vscode.window.showWarningMessage('افتح ملف ‎.ar الأول.');
    if (doc.isUntitled || (doc.isDirty && !await doc.save())) return vscode.window.showWarningMessage('احفظ الملف الأول.');
    if (!py) await load();
    if (!py) return;
    terminal?.dispose();
    terminal = vscode.window.createTerminal({ name: 'ar: ' + path.basename(doc.fileName), shellPath: py,
      shellArgs: [...(frozen ? [] : [path.join(root, 'run.py')]), command, doc.fileName], cwd: path.dirname(doc.fileName), env: env(root) });
    terminal.show();
  }
  for (const [id, c] of [['run', 'run'], ['check', 'check'], ['compile', 'compile'], ['build', 'build']])
    ctx.subscriptions.push(vscode.commands.registerCommand('arlang.' + id, u => cli(c, u)));

  // تعريفات الملف: دوال وأصناف ومتغيرات
  function symbols(doc) {
    const out = [];
    for (let i = 0; i < doc.lineCount; i++) {
      const t = doc.lineAt(i).text;
      const m = t.match(/^(\s*)(دالة|داله|فئة|صنف)\s+([\p{L}_][\p{L}\p{M}\p{N}_]*)(.*)$/u)
        || t.match(/^()()([\p{L}_][\p{L}\p{M}\p{N}_]*)\s*=(?!=)/u);
      if (!m || (!m[2] && out.some(s => s.name === m[3]))) continue;
      const start = t.indexOf(m[3], m[1].length + m[2].length);
      out.push({ name: m[3], sig: t.trim().replace(/:$/, ''),
        kind: !m[2] ? vscode.SymbolKind.Variable : /دال/.test(m[2]) ? vscode.SymbolKind.Function : vscode.SymbolKind.Class,
        range: new vscode.Range(i, start, i, start + m[3].length) });
    }
    return out;
  }
  const word = (d, p) => { const r = d.getWordRangeAtPosition(p, WORD); return r && d.getText(r); };
  const L = vscode.languages, K = vscode.CompletionItemKind;
  ctx.subscriptions.push(
    L.registerCompletionItemProvider('ar', { provideCompletionItems(d, p) {
      const item = (n, kind, detail) => Object.assign(new vscode.CompletionItem(n, kind), { detail });
      const map = (o, kind) => Object.entries(o).map(([a, e]) => item(a, kind, e.split('\n')[0]));
      const before = d.lineAt(p).text.slice(0, p.character);
      if (/\.[\p{L}\p{M}\p{N}_]*$/u.test(before)) return map(meta.attrs, K.Method);
      if (/(استيراد|استورد)\s+\S*$/.test(before)) return map(meta.modules, K.Module);
      const local = symbols(d).map(s => item(s.name, s.kind === 11 ? K.Function : s.kind === 4 ? K.Class : K.Variable, s.sig));
      return [...local, ...map(meta.keywords, K.Keyword), ...map(meta.builtins, K.Function)];
    } }, '.'),
    L.registerHoverProvider('ar', { provideHover(d, p) {
      const w = word(d, p); if (!w) return;
      const s = symbols(d).find(x => x.name === w);
      const t = s ? s.sig : meta.keywords[w] ? `${w} ← ${meta.keywords[w]}` : w in meta.builtins ? `${w} (مدمجة)\n${meta.builtins[w]}`
        : meta.attrs[w] ? `.${w} ← .${meta.attrs[w]}` : meta.modules[w] ? `${w} ← ${meta.modules[w]}` : null;
      if (t) return new vscode.Hover(new vscode.MarkdownString().appendCodeblock(t, 'ar'));
    } }),
    L.registerDocumentSymbolProvider('ar', { provideDocumentSymbols: d =>
      symbols(d).map(s => new vscode.DocumentSymbol(s.name, s.sig, s.kind, d.lineAt(s.range.start.line).range, s.range)) }),
    L.registerDefinitionProvider('ar', { provideDefinition(d, p) {
      const s = symbols(d).find(x => x.name === word(d, p));
      if (s) return new vscode.Location(d.uri, s.range);
    } }),
    vscode.workspace.onDidOpenTextDocument(check),
    vscode.workspace.onDidChangeTextDocument(e => later(e.document)),
    vscode.workspace.onDidCloseTextDocument(d => { clearTimeout(timers.get(d)); timers.delete(d); diags.delete(d.uri); }),
    vscode.window.onDidChangeActiveTextEditor(showStatus),
    vscode.workspace.onDidChangeConfiguration(e => e.affectsConfiguration('arlang') && load())
  );
  showStatus(vscode.window.activeTextEditor);
  await load();
  vscode.workspace.textDocuments.forEach(check);
}
module.exports = { activate };
