// Tests for vulnix-issues.js. Run with: node --test ci/test_vulnix_issues.js
const test = require('node:test');
const assert = require('node:assert/strict');
const issues = require('./vulnix-issues.js');

const DAY = 24 * 60 * 60 * 1000;
const NOW = Date.parse('2027-01-20T05:17:00Z');

// A stand-in for github-script's client, recording every write.
function fakeGitHub({ open = [], comments = {}, search = [], labels = [] } = {}) {
  const calls = [];
  let next = 500;
  const record = (name, result = {}) => async args => {
    calls.push([name, args]);
    return { data: typeof result === 'function' ? result(args) : result };
  };
  const github = {
    calls,
    paginate: async (fn, args) => (await fn(args)).data,
    rest: {
      issues: {
        getLabel: async ({ name }) => {
          if (labels.includes(name)) return { data: {} };
          const error = new Error('Not Found');
          error.status = 404;
          throw error;
        },
        createLabel: record('createLabel'),
        listForRepo: async () => ({ data: open }),
        listComments: async ({ issue_number }) => ({ data: comments[issue_number] || [] }),
        create: record('create', () => ({ number: next++ })),
        update: record('update'),
        createComment: record('createComment'),
        addLabels: record('addLabels'),
      },
      search: {
        issuesAndPullRequests: async () => ({ data: { items: search } }),
      },
      pulls: {
        get: async () => ({ data: { merged: true, merge_commit_sha: 'abc', head: { sha: 'def' }, base: { ref: 'staging' } } }),
      },
      repos: {
        compareCommits: async () => ({ data: { status: 'diverged' } }),
      },
    },
  };
  return github;
}

const context = { repo: { owner: 'o', repo: 'r' }, serverUrl: 'https://github.com', runId: 1 };
const core = { info: () => {} };
const opts = { now: NOW, sleep: async () => {} };

const ffmpeg = {
  versions: ['9.1'],
  cves: { 'CVE-2026-1': { cvss: 7, kev: null, description: '' } },
  triaged: [],
  statements: [{ id: 'ffmpeg-9.1-filters', until: '2027-01-17', expired: true, mitigation: 'avoid filtergraphs.', cves: ['CVE-2026-1'] }],
};
const data = { host: 'framework-13', kev_catalogue: 'v', triaged: {}, packages: { ffmpeg } };

function existingIssue(github, pkgData = data, extra = {}) {
  // Render the body the way a previous run would have.
  const state = {
    pname: 'ffmpeg',
    hosts: { 'framework-13': { versions: ['9.1'], cves: { 'CVE-2026-1': { cvss: 7, kev: null } }, statements: pkgData.packages.ffmpeg.statements } },
  };
  return {
    number: 42,
    title: issues.titleFor('ffmpeg'),
    created_at: new Date(NOW - 2 * DAY).toISOString(),
    labels: [{ name: issues.LABEL }],
    body: issues.render(state, []),
    ...extra,
  };
}

test('opens an issue for a new package, with labels created', async () => {
  const github = fakeGitHub();
  await issues.sync({ github, context, core }, data, opts);
  const names = github.calls.map(([n]) => n);
  assert.deepEqual(names.filter(n => n === 'createLabel').length, 2);
  const [, created] = github.calls.find(([n]) => n === 'create');
  assert.equal(created.title, 'Vulnerable package on main: ffmpeg');
  assert.deepEqual(created.labels, ['vulnerability']);
  assert.match(created.body, /ffmpeg-9.1-filters`, accepted until 2027-01-17 \(expired\): avoid filtergraphs\./);
  assert.match(created.body, /No Nixpkgs issue or pull request mentions/);
  assert.equal(issues.parseState(created.body).hosts['framework-13'].cves['CVE-2026-1'].cvss, 7);
});

test('leaves an unchanged issue alone', async () => {
  const github = fakeGitHub({ labels: [issues.LABEL, issues.OVERDUE] });
  github.rest.issues.listForRepo = async () => ({ data: [existingIssue(github)] });
  await issues.sync({ github, context, core }, data, opts);
  assert.deepEqual(github.calls, []);
});

test('links Nixpkgs pull requests and says whether they reached nixos-unstable', async () => {
  const github = fakeGitHub({
    search: [{ number: 123, title: 'ffmpeg: fix @someone | #99', html_url: 'https://github.com/NixOS/nixpkgs/pull/123', state: 'closed', pull_request: {}, updated_at: '2027-01-19' }],
  });
  await issues.sync({ github, context, core }, data, opts);
  const [, created] = github.calls.find(([n]) => n === 'create');
  assert.match(created.body, /Pull request `NixOS\/nixpkgs#123`:/);
  assert.doesNotMatch(created.body, /github\.com\/NixOS\/nixpkgs\/pull/);
  assert.match(created.body, /merged into `staging`, not yet in `nixos-unstable`/);
  assert.match(created.body, /@​someone \\\| #​99/);
});

test('labels an issue after a week and comments each further week, once', async () => {
  const github = fakeGitHub({ labels: [issues.LABEL, issues.OVERDUE] });
  const issue = existingIssue(github, data, { created_at: new Date(NOW - 15 * DAY).toISOString() });
  github.rest.issues.listForRepo = async () => ({ data: [issue] });
  await issues.sync({ github, context, core }, data, opts);
  assert.deepEqual(github.calls.find(([n]) => n === 'addLabels')[1].labels, ['vulnerability: overdue']);
  const comment = github.calls.find(([n]) => n === 'createComment')[1].body;
  assert.match(comment, /open for 2 weeks/);

  const again = fakeGitHub({ labels: [issues.LABEL, issues.OVERDUE], comments: { 42: [{ body: comment }] } });
  again.rest.issues.listForRepo = async () => ({ data: [{ ...issue, labels: [{ name: issues.OVERDUE }] }] });
  await issues.sync({ github: again, context, core }, data, opts);
  assert.deepEqual(again.calls, []);
});

test('closes an issue whose CVEs are now triaged, or gone', async () => {
  const github = fakeGitHub({ labels: [issues.LABEL, issues.OVERDUE] });
  github.rest.issues.listForRepo = async () => ({ data: [existingIssue(github)] });
  await issues.sync({ github, context, core }, { ...data, packages: {}, triaged: { ffmpeg: ['CVE-2026-1'] } }, opts);
  assert.match(github.calls.find(([n]) => n === 'createComment')[1].body, /a triage statement now covers CVE-2026-1\. Closing\./);
  assert.equal(github.calls.find(([n]) => n === 'update')[1].state, 'closed');

  assert.match(issues.closingNote(['CVE-1', 'CVE-2'], ['CVE-1']), /covers CVE-1; and the scan no longer reports CVE-2, so a new version fixed it/);
});

test('closes the old per-host issue', async () => {
  const github = fakeGitHub({ labels: [issues.LABEL, issues.OVERDUE] });
  github.rest.issues.listForRepo = async () => ({ data: [{ number: 204, title: 'vulnix findings on main (framework-13)', body: '' }] });
  await issues.sync({ github, context, core }, { ...data, packages: {} }, opts);
  assert.match(github.calls[0][1].body, /one issue per package/);
  assert.deepEqual(github.calls[1], ['update', { owner: 'o', repo: 'r', issue_number: 204, state: 'closed' }]);
});
