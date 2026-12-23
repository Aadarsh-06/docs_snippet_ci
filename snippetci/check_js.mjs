// stdin: JSON array of sources. stdout: JSON array of null | error message.
// Parses only. Nothing is executed. Needs: node --experimental-vm-modules
import vm from 'node:vm';
import fs from 'node:fs';
const attempt = (f) => { try { f(); return null; } catch (e) { return e.message; } };
const results = JSON.parse(fs.readFileSync(0, 'utf8')).map((src) => {
  const script = attempt(() => new vm.Script(src));
  if (!script) return null;
  if (!attempt(() => new vm.Script(`(async function(){${src}\n})`))) return null; // fragment
  const esm = attempt(() => new vm.SourceTextModule(src));
  return esm && /^\s*(import|export)\b/m.test(src) ? esm : esm && script;
});
console.log(JSON.stringify(results));
