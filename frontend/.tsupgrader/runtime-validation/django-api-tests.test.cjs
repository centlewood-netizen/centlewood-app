const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const test = require('node:test');

const projectRoot = path.resolve(__dirname, '..', '..', '..');
const pythonPath = path.join(projectRoot, 'env', 'Scripts', 'python.exe');
const testScript = 'import os; import centlewood.settings as settings; '
  + "settings.DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':':memory:'}}; "
  + "os.environ['DJANGO_SETTINGS_MODULE']='centlewood.settings'; "
  + 'import django; django.setup(); '
  + 'from django.core.management import call_command; '
  + "call_command('test','centlewood.api.tests',verbosity=1)";

test('Django admin API tests pass', () => {
  const result = spawnSync(pythonPath, ['-c', testScript], {
    cwd: projectRoot,
    encoding: 'utf8',
  });

  assert.ifError(result.error);
  assert.equal(result.status, 0, `${result.stdout}\n${result.stderr}`);
  const output = `${result.stdout}\n${result.stderr}`;
  const testCount = output.match(/Ran (\d+) tests? in/)
    || output.match(/Found (\d+) test\(s\)\./);
  assert.ok(testCount, `Django test count was not found:\n${output}`);
  const passed = Number(testCount[1]);
  assert.ok(passed > 0, 'Django reported no tests');
  console.log(`Tests: ${passed} passed, ${passed} total`);
});
