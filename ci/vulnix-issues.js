// Keep one issue open per package that has CVEs with no triage statement on
// main (ADR 0034). vulnix-scheduled.yml runs this once per host, one host at
// a time, with the JSON from `ci/vulnix-gate.py nightly`.
//
// Each issue:
//   - is labelled `vulnerability` and titled after the package
//   - lists the findings for each host, with CVSS and KEV status
//   - quotes any accepted-risk statement for the package, expired or not,
//     whose mitigation says what to avoid until a fix lands
//   - names, as plain text, the Nixpkgs issues and pull requests that
//     mention the CVEs, and
//     says whether each merged fix has reached nixos-unstable
//   - is edited only when that content changes, so it notifies only then
//   - gets the `vulnerability: overdue` label after 7 days open, and a
//     comment each further week; it never blocks pull requests
//   - closes when no host reports the package, saying whether its CVEs are
//     now triaged or no longer reported
//
// The body ends with a hidden JSON block holding each host's findings, so
// each host's run can update its own part and keep the others.

const LABEL = 'vulnerability';
const OVERDUE = 'vulnerability: overdue';
const STATE = /<!-- vulnix-issue (\{.*\}) -->/;
const NVD = 'https://nvd.nist.gov/vuln/detail/';
const DAY = 24 * 60 * 60 * 1000;
// GitHub's search API allows 30 requests a minute, and up to five OR
// operators in a query.
const SEARCH_PAUSE_MS = 2500;
const SEARCH_CHUNK = 5;
const LINKS_PER_PACKAGE = 10;

const titleFor = pname => `Vulnerable package on main: ${pname}`;
const legacyTitle = host => `vulnix findings on main (${host})`;

function parseState(body) {
  const match = (body || '').match(STATE);
  if (!match) return null;
  try {
    return JSON.parse(match[1]);
  } catch {
    return null;
  }
}

// Text from Nixpkgs is someone else's: stop it breaking the table, pinging
// people or linking to this repository's issues.
function escape(text) {
  return String(text)
    .replace(/[\\|<>`[\]*_]/g, c => `\\${c}`)
    .replace(/@/g, '@​')
    .replace(/#(\d)/g, '#​$1')
    .replace(/\s+/g, ' ')
    .trim();
}

function allCves(state) {
  const cves = new Set();
  for (const host of Object.values(state.hosts)) {
    for (const cve of Object.keys(host.cves)) cves.add(cve);
  }
  return [...cves].sort();
}

function describeLink(link) {
  const kind = link.pr ? 'Pull request' : 'Issue';
  let status;
  if (!link.pr) status = link.state;
  else if (!link.merged) status = link.state === 'open' ? 'open' : 'closed without merging';
  else if (link.inUnstable === true) status = `merged into \`${link.base}\`, in \`nixos-unstable\``;
  else if (link.inUnstable === false) status = `merged into \`${link.base}\`, not yet in \`nixos-unstable\``;
  else status = `merged into \`${link.base}\``;
  // A code span, not a link: a link would add a "mentioned this" entry to
  // the Nixpkgs issue every time one of these issues opens (#212).
  return `- ${kind} \`NixOS/nixpkgs#${link.number}\`: ${escape(link.title)} (${status})`;
}

function render(state, links) {
  const { pname } = state;
  const out = [
    `\`${pname}\` has CVEs with no triage statement on \`main\`. ` +
      "The nightly scan keeps this issue up to date. It doesn't block pull requests " +
      '([ADR 0034](https://github.com/huwd/declarative_laptop/blob/main/docs/decisions/0034-gate-pull-requests-on-new-vulnerabilities.md)).',
    '',
    '### Findings',
    '',
    '| Host | Version | CVE | CVSS | In CISA KEV |',
    '| --- | --- | --- | --- | --- |',
  ];
  const kev = [];
  for (const host of Object.keys(state.hosts).sort()) {
    const h = state.hosts[host];
    const cves = Object.entries(h.cves).sort(
      ([a, x], [b, y]) => (y.cvss || 0) - (x.cvss || 0) || a.localeCompare(b),
    );
    for (const [cve, info] of cves) {
      if (info.kev) kev.push(cve);
      out.push(
        `| ${host} | ${h.versions.join(', ')} | [${cve}](${NVD}${cve}) | ${info.cvss ?? ''} | ${info.kev ? `since ${info.kev}` : 'no'} |`,
      );
    }
  }
  out.push('');
  if (kev.length) {
    out.push(
      `> [!CAUTION]\n> ${[...new Set(kev)].join(', ')} ${kev.length === 1 ? 'is' : 'are'} being exploited in the wild, ` +
        'so pull requests fail until triaged. Mention KEV in the assessment.',
      '',
    );
  }

  out.push('### Until it’s fixed', '');
  const statements = new Map();
  for (const h of Object.values(state.hosts)) {
    for (const s of h.statements || []) statements.set(s.id, s);
  }
  if (statements.size === 0) {
    out.push('No triage statement covers this package yet, so there’s no agreed mitigation.');
  } else {
    for (const s of [...statements.values()].sort((a, b) => a.id.localeCompare(b.id))) {
      const when = s.until ? `, accepted until ${s.until}${s.expired ? ' (expired)' : ''}` : '';
      const mitigation = s.mitigation ? `: ${s.mitigation}` : ', with no mitigation recorded.';
      out.push(`- \`${s.id}\`${when}${mitigation}`);
    }
  }
  out.push('');

  out.push('### In Nixpkgs', '');
  if (links === null) {
    out.push('The search of Nixpkgs failed in the latest run; it’s retried each night.');
  } else if (links.length === 0) {
    const q = encodeURIComponent(allCves(state).join(' OR '));
    out.push(`No Nixpkgs issue or pull request mentions these CVEs yet ([search](https://github.com/NixOS/nixpkgs/issues?q=${q})).`);
  } else {
    for (const link of links) out.push(describeLink(link));
  }
  out.push(
    '',
    '### What to do',
    '',
    'Assess each CVE and add a statement to `triage/vulnerabilities.ttl` ' +
      '([how](https://github.com/huwd/declarative_laptop/blob/main/docs/vulnerability-triage.md)), ' +
      'or update the package. This issue closes itself when no host reports a finding for ' +
      `\`${pname}\` without a triage statement.`,
    '',
    `<!-- vulnix-issue ${JSON.stringify(state)} -->`,
  );
  return out.join('\n');
}

// Pull requests and issues in Nixpkgs that mention the CVEs, newest first.
// Returns null if the search fails, so the body can say so.
async function nixpkgsLinks(github, cves, sleep) {
  const found = new Map();
  try {
    for (let i = 0; i < cves.length; i += SEARCH_CHUNK) {
      const terms = cves.slice(i, i + SEARCH_CHUNK).map(c => `"${c}"`).join(' OR ');
      if (i > 0) await sleep(SEARCH_PAUSE_MS);
      const { data } = await github.rest.search.issuesAndPullRequests({
        q: `repo:NixOS/nixpkgs ${terms}`,
        sort: 'updated',
        per_page: LINKS_PER_PACKAGE,
      });
      for (const item of data.items) {
        found.set(item.number, {
          number: item.number,
          title: item.title,
          url: item.html_url,
          state: item.state,
          pr: Boolean(item.pull_request),
          updated: item.updated_at,
        });
      }
    }
  } catch (error) {
    return null;
  }
  const links = [...found.values()]
    .sort((a, b) => b.updated.localeCompare(a.updated) || b.number - a.number)
    .slice(0, LINKS_PER_PACKAGE);
  for (const link of links.filter(l => l.pr)) {
    try {
      const { data: pr } = await github.rest.pulls.get({
        owner: 'NixOS', repo: 'nixpkgs', pull_number: link.number,
      });
      link.merged = pr.merged;
      link.base = pr.base.ref;
      if (pr.merged) {
        // The fix is in nixos-unstable when the PR's head commit is an
        // ancestor of it, as after a merge commit, or its merge commit is,
        // as after a rebase or squash. GitHub's merge_commit_sha can be a
        // test merge that no branch holds, which compare reports as 404.
        for (const sha of [pr.head.sha, pr.merge_commit_sha].filter(Boolean)) {
          const ancestor = await isAncestor(github, sha);
          if (ancestor !== null) link.inUnstable = ancestor;
          if (ancestor) break;
        }
      }
    } catch {
      // Leave what's known; describeLink says less.
    }
  }
  // The update time changes whenever anyone comments, so leave it out of
  // the body: it would edit the issue every night.
  return links.map(({ updated, ...rest }) => rest);
}

// true or false, or null when compare can't answer.
async function isAncestor(github, sha) {
  try {
    const { data } = await github.rest.repos.compareCommits({
      owner: 'NixOS', repo: 'nixpkgs', base: sha, head: 'nixos-unstable', per_page: 1,
    });
    return data.status === 'ahead' || data.status === 'identical';
  } catch {
    return null;
  }
}

async function ensureLabel(github, owner, repo, name, color, description) {
  try {
    await github.rest.issues.getLabel({ owner, repo, name });
  } catch (error) {
    if (error.status !== 404) throw error;
    await github.rest.issues.createLabel({ owner, repo, name, color, description });
  }
}

async function escalate(github, owner, repo, issue, now) {
  const days = Math.floor((now - Date.parse(issue.created_at)) / DAY);
  if (days < 7) return;
  const labels = (issue.labels || []).map(l => (typeof l === 'string' ? l : l.name));
  if (!labels.includes(OVERDUE)) {
    await github.rest.issues.addLabels({ owner, repo, issue_number: issue.number, labels: [OVERDUE] });
  }
  const weeks = Math.floor(days / 7);
  if (weeks < 2) return;
  const marker = `<!-- vulnix-overdue ${weeks} -->`;
  const comments = await github.paginate(github.rest.issues.listComments, {
    owner, repo, issue_number: issue.number,
  });
  if (comments.some(c => c.body.includes(marker))) return;
  await github.rest.issues.createComment({
    owner, repo, issue_number: issue.number,
    body: `This has been open for ${weeks} weeks. Triage the findings, or update the package if Nixpkgs has a fix.\n${marker}`,
  });
}

function closingNote(previous, triagedNow) {
  const covered = previous.filter(c => triagedNow.includes(c));
  const gone = previous.filter(c => !triagedNow.includes(c));
  const parts = [];
  if (covered.length) parts.push(`a triage statement now covers ${covered.join(', ')}`);
  if (gone.length) {
    parts.push(`the scan no longer reports ${gone.join(', ')}, so a new version fixed ${gone.length === 1 ? 'it' : 'them'} or the package left the closure`);
  }
  return parts.join('; and ');
}

async function sync({ github, context, core }, data, options = {}) {
  const { owner, repo } = context.repo;
  const { host } = data;
  const now = options.now ?? Date.now();
  const sleep = options.sleep ?? (ms => new Promise(r => setTimeout(r, ms)));
  const runUrl = `${context.serverUrl}/${owner}/${repo}/actions/runs/${context.runId}`;

  await ensureLabel(github, owner, repo, LABEL, 'b60205', 'A package on main has CVEs with no triage statement');
  await ensureLabel(github, owner, repo, OVERDUE, 'd93f0b', 'Open for more than a week');

  const open = await github.paginate(github.rest.issues.listForRepo, { owner, repo, state: 'open' });
  const byPackage = new Map();
  for (const issue of open) {
    if (issue.pull_request) continue;
    if (issue.title === legacyTitle(host)) {
      await github.rest.issues.createComment({
        owner, repo, issue_number: issue.number,
        body: `The nightly scan now keeps [one issue per package](https://github.com/${owner}/${repo}/issues?q=is%3Aissue+is%3Aopen+label%3A${LABEL}) instead (ADR 0034). Closing.`,
      });
      await github.rest.issues.update({ owner, repo, issue_number: issue.number, state: 'closed' });
      continue;
    }
    const state = parseState(issue.body);
    if (state && state.pname) byPackage.set(state.pname, { issue, state });
  }

  for (const [pname, pkg] of Object.entries(data.packages)) {
    const found = byPackage.get(pname);
    const state = found ? found.state : { pname, hosts: {} };
    state.hosts[host] = {
      versions: pkg.versions,
      cves: Object.fromEntries(
        Object.entries(pkg.cves).map(([cve, v]) => [cve, { cvss: v.cvss, kev: v.kev }]),
      ),
      statements: pkg.statements,
    };
    const links = await nixpkgsLinks(github, allCves(state), sleep);
    await sleep(SEARCH_PAUSE_MS);
    const body = render(state, links);
    if (!found) {
      const { data: created } = await github.rest.issues.create({
        owner, repo, title: titleFor(pname), body, labels: [LABEL],
      });
      core.info(`Opened #${created.number} for ${pname}`);
      continue;
    }
    if (body !== (found.issue.body || '').replace(/\r\n/g, '\n')) {
      await github.rest.issues.update({ owner, repo, issue_number: found.issue.number, body });
      core.info(`Updated #${found.issue.number} for ${pname}`);
    }
    await escalate(github, owner, repo, found.issue, now);
  }

  for (const [pname, { issue, state }] of byPackage) {
    if (pname in data.packages || !state.hosts[host]) continue;
    const previous = Object.keys(state.hosts[host].cves);
    const note = closingNote(previous, (data.triaged || {})[pname] || []);
    delete state.hosts[host];
    if (Object.keys(state.hosts).length === 0) {
      await github.rest.issues.createComment({
        owner, repo, issue_number: issue.number,
        body: `[The latest scan](${runUrl}) of \`main\` has no untriaged findings for \`${pname}\`: ${note}. Closing.`,
      });
      await github.rest.issues.update({
        owner, repo, issue_number: issue.number, state: 'closed', state_reason: 'completed',
      });
      core.info(`Closed #${issue.number} for ${pname}`);
    } else {
      await github.rest.issues.update({
        owner, repo, issue_number: issue.number, body: render(state, await nixpkgsLinks(github, allCves(state), sleep)),
      });
      await github.rest.issues.createComment({
        owner, repo, issue_number: issue.number,
        body: `[The latest scan](${runUrl}) of \`${host}\` has no untriaged findings for \`${pname}\`: ${note}.`,
      });
    }
  }
}

module.exports = { sync, render, parseState, escape, closingNote, titleFor, LABEL, OVERDUE };
