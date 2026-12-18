'use strict';

const $ = (id) => document.getElementById(id);
let originalText = '';
let latestIssues = [];
const accepted = new Map();

$('checkBtn').addEventListener('click', async () => {
  originalText = $('inputText').value;
  accepted.clear();
  $('status').textContent = 'Checking…';
  $('issues').replaceChildren();
  try {
    const response = await fetch('/api/check', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: originalText, multilingual: $('multi').checked })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Unable to check text.');
    latestIssues = data.issues;
    $('original').textContent = data.original;
    $('corrected').textContent = data.original;
    renderHighlights(data.original, data.issues);
    renderIssues(data.issues);
    renderRetained(data.retained || []);
    $('acceptAll').disabled = !data.issues.some((i) => i.suggestions.length);
    const lexiconNote = data.lexicon.includes('fallback') ? ' Offline fallback lexicon active; install requirements for full dictionary.' : '';
    $('status').textContent = `${data.issues.length} potential issue(s) found.${lexiconNote}`;
  } catch (error) {
    $('status').textContent = error.message;
  }
});

function renderHighlights(text, issues) {
  const fragment = document.createDocumentFragment();
  let cursor = 0;
  [...issues].sort((a, b) => a.start - b.start).forEach((issue) => {
    if (issue.start < cursor) return;
    fragment.append(document.createTextNode(text.slice(cursor, issue.start)));
    const mark = document.createElement('mark');
    mark.title = `Potential ${issue.type} issue`;
    mark.textContent = text.slice(issue.start, issue.end);
    fragment.append(mark);
    cursor = issue.end;
  });
  fragment.append(document.createTextNode(text.slice(cursor)));
  $('highlighted').replaceChildren(fragment);
}

function renderIssues(issues) {
  const root = $('issues');
  root.replaceChildren();
  if (!issues.length) {
    root.textContent = 'No potential issues detected.';
    return;
  }
  issues.forEach((issue, index) => {
    const card = document.createElement('article');
    card.className = 'issue';
    const heading = document.createElement('p');
    const strong = document.createElement('strong');
    strong.textContent = issue.word;
    heading.append(strong, document.createTextNode(` · ${issue.type} · ${issue.explanation}`));
    card.append(heading);

    if (!issue.suggestions.length) {
      const note = document.createElement('p');
      note.textContent = 'No sufficiently reliable candidate. Original word retained.';
      card.append(note);
    }
    issue.suggestions.forEach((suggestion) => {
      const row = document.createElement('div');
      row.className = 'suggestion';
      const label = document.createElement('span');
      label.textContent = `${suggestion.word} (${suggestion.score ?? 'rule-based'})`;
      const reason = document.createElement('small');
      reason.textContent = suggestion.reason || '';
      reason.className = 'reason';
      const acceptButton = document.createElement('button');
      acceptButton.type = 'button';
      acceptButton.textContent = 'Accept';
      acceptButton.dataset.issue = index;
      acceptButton.dataset.word = suggestion.word;
      acceptButton.className = 'accept';
      acceptButton.addEventListener('click', () => {
        accepted.set(index, suggestion.word);
        updateCorrected();
        refreshAcceptedState();
      });
      const rejectButton = document.createElement('button');
      rejectButton.type = 'button';
      rejectButton.textContent = 'Reject';
      rejectButton.className = 'secondary';
      rejectButton.addEventListener('click', () => {
        accepted.delete(index);
        updateCorrected();
        refreshAcceptedState();
      });
      row.append(label, reason, acceptButton, rejectButton);
      card.append(row);
    });
    root.append(card);
  });
}

function updateCorrected() {
  let corrected = originalText;
  // Apply replacements from right to left so original character offsets remain valid.
  [...accepted.entries()].sort((a, b) => latestIssues[b[0]].start - latestIssues[a[0]].start)
    .forEach(([index, replacement]) => {
      const issue = latestIssues[index];
      corrected = corrected.slice(0, issue.start) + replacement + corrected.slice(issue.end);
    });
  $('corrected').textContent = corrected;
  fetch('/api/print', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ original: originalText, corrected })
  }).catch(() => { $('status').textContent = 'Correction applied locally; terminal logging was unavailable.'; });
}

$('copyBtn').addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText($('corrected').textContent);
    $('status').textContent = 'Corrected text copied.';
  } catch (_) {
    $('status').textContent = 'Clipboard access unavailable in this browser context.';
  }
});

function renderRetained(items) {
  const root = $('retained');
  if (!root) return;
  root.replaceChildren();
  if (!items.length) { root.textContent = 'None.'; return; }
  items.forEach((item) => {
    const p = document.createElement('p');
    p.textContent = `${item.word}: ${item.reason}`;
    root.append(p);
  });
}

function refreshAcceptedState() {
  document.querySelectorAll('button.accept').forEach((btn) => {
    const chosen = accepted.get(Number(btn.dataset.issue)) === btn.dataset.word;
    btn.textContent = chosen ? 'Accepted \u2713' : 'Accept';
    btn.style.background = chosen ? '#1f7a3d' : '';
  });
  const n = accepted.size;
  $('status').textContent = n ? `${n} correction(s) accepted. See the corrected text below.` : $('status').textContent;
}

$('acceptAll').addEventListener('click', () => {
  latestIssues.forEach((issue, index) => {
    if (issue.suggestions.length) accepted.set(index, issue.suggestions[0].word);
  });
  updateCorrected();
  refreshAcceptedState();
});
