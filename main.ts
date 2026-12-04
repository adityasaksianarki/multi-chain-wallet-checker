// Nonogram solver: exact line DP propagation (dirty queue) + line-branching search.
// Deterministic: all budgets are work counters, never the clock.
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const I = process.env.MAKEFUN_INPUT_DIR ?? '/input';
const O = process.env.MAKEFUN_OUTPUT_DIR ?? '/output';

// ---------------- puzzle ----------------
function parse(text) {
  const L = text.trim().split('\n');
  const [W, H] = L[0].split(' ').map(Number);
  const cl = (s) => (s.trim() === '0' ? [] : s.trim().split(' ').map(Number));
  return { W, H, R: L.slice(1, 1 + H).map(cl), C: L.slice(1 + H, 1 + H + W).map(cl) };
}

// ---------------- line solver ----------------
// s: Int8Array length n, 0 unknown, 1 filled, 2 empty. c: clue array.
// F0[i][j] = first i cells hold first j blocks, cell i-1 empty (or i==0).
// F1[i][j] = same but cell i-1 is the last cell of block j-1.
// G0[i][j] = cells [i,n) hold blocks j..k-1, starting in a gap state.
// Returns: 0 ok, -1 contradiction. `forced` gets 1/2 for forced cells.
function lineSolve(s, n, c, forced, F0, F1, G0, pre, canF, canE) {
  const k = c.length;
  const W = k + 1;
  pre[0] = 0;
  for (let i = 0; i < n; i++) pre[i + 1] = pre[i] + (s[i] === 2 ? 1 : 0);
  const fillable = (a, b) => pre[b] - pre[a] === 0;
  F0.fill(0); F1.fill(0); G0.fill(0);
  F0[0] = 1;
  for (let i = 0; i < n; i++) {
    const si = s[i];
    for (let j = 0; j <= k; j++) {
      if (F0[i * W + j]) {
        if (si !== 1) F0[(i + 1) * W + j] = 1;
        if (j < k) {
          const L = c[j];
          if (i + L <= n && fillable(i, i + L)) F1[(i + L) * W + j + 1] = 1;
        }
      }
      if (F1[i * W + j] && si !== 1) F0[(i + 1) * W + j] = 1;
    }
  }
  if (!F0[n * W + k] && !F1[n * W + k]) return -1;
  G0[n * W + k] = 1;
  for (let i = n - 1; i >= 0; i--) {
    const si = s[i];
    for (let j = k; j >= 0; j--) {
      let v = 0;
      if (si !== 1 && G0[(i + 1) * W + j]) v = 1;
      if (!v && j < k) {
        const L = c[j];
        if (i + L <= n && fillable(i, i + L)) {
          if (i + L === n) { if (j + 1 === k) v = 1; }
          else if (s[i + L] !== 1 && G0[(i + L + 1) * W + j + 1]) v = 1;
        }
      }
      G0[i * W + j] = v;
    }
  }
  let changed = 0;
  for (let x = 0; x < n; x++) { forced[x] = 0; canF[x] = 0; canE[x] = 0; }
  for (let x = 0; x < n; x++) {
    if (s[x] !== 1) {
      for (let j = 0; j <= k; j++) {
        if ((F0[x * W + j] || F1[x * W + j]) && G0[(x + 1) * W + j]) { canE[x] = 1; break; }
      }
    }
  }
  for (let j = 0; j < k; j++) {
    const L = c[j];
    for (let t = 0; t + L <= n; t++) {
      if (!F0[t * W + j]) continue;
      if (!fillable(t, t + L)) continue;
      let ok = false;
      if (t + L === n) ok = (j + 1 === k);
      else if (s[t + L] !== 1 && G0[(t + L + 1) * W + j + 1]) ok = true;
      if (!ok) continue;
      for (let x = t; x < t + L; x++) canF[x] = 1;
    }
  }
  for (let x = 0; x < n; x++) {
    if (s[x] === 1) { if (!canF[x]) return -1; }
    else if (s[x] === 2) { if (!canE[x]) return -1; }
    else {
      if (canF[x] && !canE[x]) { forced[x] = 1; changed = 1; }
      else if (canE[x] && !canF[x]) { forced[x] = 2; changed = 1; }
      else if (!canF[x] && !canE[x]) return -1;
    }
  }
  return changed;
}

// Count feasible placements of a line (cap at `cap`), optionally collect them.
// Uses F0/G0/pre from a prior lineSolve call on the same line.
function countPlacements(s, n, c, F0, G0, pre, cap, out, starts) {
  const k = c.length;
  const W = k + 1;
  const fillable = (a, b) => pre[b] - pre[a] === 0;
  let count = 0;
  function dfs(j, pos) {
    if (count >= cap) return;
    if (j === k) { count++; if (out) out.push(Array.from(starts.subarray(0, k))); return; }
    const L = c[j];
    for (let t = pos; t + L <= n; t++) {
      if (!F0[t * W + j]) continue;
      if (!fillable(t, t + L)) continue;
      let ok = false;
      if (t + L === n) ok = (j + 1 === k);
      else if (s[t + L] !== 1 && G0[(t + L + 1) * W + j + 1]) ok = true;
      if (!ok) continue;
      starts[j] = t;
      dfs(j + 1, t + L + 1);
      if (count >= cap) return;
    }
  }
  dfs(0, 0);
  return count;
}

// ---------------- solver ----------------
let NODES = 0;
let NODE_CAP = 12000; // global work budget across the whole set (deterministic)

function solvePuzzle(puz) {
  const { W, H, R, C } = puz;
  const n = W * H;
  const grid = new Int8Array(n);
  const maxN = Math.max(W, H);
  const maxK = 40;
  const F0 = new Uint8Array((maxN + 1) * (maxK + 1));
  const F1 = new Uint8Array((maxN + 1) * (maxK + 1));
  const G0 = new Uint8Array((maxN + 1) * (maxK + 1));
  const pre = new Int16Array(maxN + 1);
  const forced = new Int8Array(maxN);
  const canF = new Uint8Array(maxN);
  const canE = new Uint8Array(maxN);
  const lineBuf = new Int8Array(maxN);
  const starts = new Int16Array(maxK);
  const chg = new Int32Array(maxN); // changed cell indices of one line (as grid indices)
  const q = [];
  const inQ = new Uint8Array(W + H);

  // Solve one line, apply forced cells. Returns -1 contradiction, 0 no change, 1 changed.
  // chg[0..chgN) holds grid indices of newly set cells.
  let chgN = 0;
  function solveLine(id) {
    const isRow = id < H;
    const idx = isRow ? id : id - H;
    const len = isRow ? W : H;
    const clues = isRow ? R[idx] : C[idx];
    if (isRow) { for (let x = 0; x < W; x++) lineBuf[x] = grid[idx * W + x]; }
    else { for (let y = 0; y < H; y++) lineBuf[y] = grid[y * W + idx]; }
    const r = lineSolve(lineBuf, len, clues, forced, F0, F1, G0, pre, canF, canE);
    if (r < 0) return -1;
    if (r === 0) return 0;
    chgN = 0;
    if (isRow) {
      for (let x = 0; x < W; x++) {
        if (forced[x] && grid[idx * W + x] === 0) {
          grid[idx * W + x] = forced[x];
          chg[chgN++] = idx * W + x;
        }
      }
    } else {
      for (let y = 0; y < H; y++) {
        if (forced[y] && grid[y * W + idx] === 0) {
          grid[y * W + idx] = forced[y];
          chg[chgN++] = y * W + idx;
        }
      }
    }
    return 1;
  }

  function propagate() {
    let qh = 0;
    q.length = 0;
    for (let i = 0; i < W + H; i++) { q.push(i); inQ[i] = 1; }
    while (qh < q.length) {
      const id = q[qh++];
      inQ[id] = 0;
      const r = solveLine(id);
      if (r < 0) return -1;
      if (r > 0) {
        const isRow = id < H;
        for (let t = 0; t < chgN; t++) {
          const g = chg[t];
          const perp = isRow ? H + (g % W) : (g / W) | 0;
          if (!inQ[perp]) { q.push(perp); inQ[perp] = 1; }
        }
      }
    }
    return 0;
  }

  function solved() {
    for (let i = 0; i < n; i++) if (grid[i] === 0) return false;
    return true;
  }

  // Static slack per line: len - (sum(clues) + blocks - 1). Smaller = more constrained.
  const lineSlack = new Int16Array(W + H);
  for (let y = 0; y < H; y++) lineSlack[y] = W - (R[y].reduce((a, b) => a + b, 0) + Math.max(0, R[y].length - 1));
  for (let x = 0; x < W; x++) lineSlack[H + x] = H - (C[x].reduce((a, b) => a + b, 0) + Math.max(0, C[x].length - 1));

  function search() {
    if (NODES++ > NODE_CAP) return false;
    if (propagate() < 0) return false;
    if (solved()) return true;
    // Pick the most constrained line (min slack) that still has unknowns.
    let bestId = -1, bestSlack = 1e9;
    for (let id = 0; id < W + H; id++) {
      if (lineSlack[id] >= bestSlack) continue;
      const isRow = id < H;
      const idx = isRow ? id : id - H;
      let hasUnk = false;
      if (isRow) { for (let x = 0; x < W; x++) if (grid[idx * W + x] === 0) { hasUnk = true; break; } }
      else { for (let y = 0; y < H; y++) if (grid[y * W + idx] === 0) { hasUnk = true; break; } }
      if (hasUnk) { bestId = id; bestSlack = lineSlack[id]; }
    }
    if (bestId < 0) {
      // No line has unknowns but grid unsolved (shouldn't happen): cell branch.
      for (let i = 0; i < n; i++) if (grid[i] === 0) {
        const save = grid.slice();
        grid[i] = 1; if (search()) return true;
        grid.set(save); grid[i] = 2; if (search()) return true;
        grid.set(save); return false;
      }
      return false;
    }
    const isRow = bestId < H;
    const idx = isRow ? bestId : bestId - H;
    const len = isRow ? W : H;
    const clues = isRow ? R[idx] : C[idx];
    if (isRow) { for (let x = 0; x < W; x++) lineBuf[x] = grid[idx * W + x]; }
    else { for (let y = 0; y < H; y++) lineBuf[y] = grid[y * W + idx]; }
    if (lineSolve(lineBuf, len, clues, forced, F0, F1, G0, pre, canF, canE) < 0) return false;
    const pls = [];
    const count = countPlacements(lineBuf, len, clues, F0, G0, pre, 4, pls, starts);
    const save = grid.slice();
    if (count >= 2 && count <= 3) {
      // Branch over the enumerated placements (count is 2 or 3).
      for (const st of pls) {
        grid.set(save);
        for (let p = 0; p < len; p++) {
          let v = 2;
          for (let b = 0; b < clues.length; b++) if (p >= st[b] && p < st[b] + clues[b]) { v = 1; break; }
          if (isRow) grid[idx * W + p] = v; else grid[p * W + idx] = v;
        }
        if (search()) return true;
      }
      grid.set(save);
      return false;
    }
    if (count <= 1) {
      // Line is forced (should have been applied by propagate); cell branch.
      for (let p = 0; p < len; p++) {
        const gi = isRow ? idx * W + p : p * W + idx;
        if (grid[gi] === 0) {
          grid.set(save); grid[gi] = 1; if (search()) return true;
          grid.set(save); grid[gi] = 2; if (search()) return true;
          grid.set(save); return false;
        }
      }
      return false;
    }
    // Many placements (>=4): cell-branch on the first unknown cell of this line.
    for (let p = 0; p < len; p++) {
      const gi = isRow ? idx * W + p : p * W + idx;
      if (grid[gi] === 0) {
        grid.set(save); grid[gi] = 1; if (search()) return true;
        grid.set(save); grid[gi] = 2; if (search()) return true;
        grid.set(save); return false;
      }
    }
    return false;
  }

  const ok = search();
  return { grid, ok };
}

// ---------------- main ----------------
for (const id of readdirSync(I).sort()) {
  const puz = parse(readFileSync(join(I, id, 'puzzle.txt'), 'utf8'));
  const { grid, ok } = solvePuzzle(puz);
  const rows = [];
  for (let y = 0; y < puz.H; y++) {
    let s = '';
    for (let x = 0; x < puz.W; x++) s += grid[y * puz.W + x] === 1 ? '#' : '.';
    rows.push(s);
  }
  mkdirSync(join(O, id), { recursive: true });
  writeFileSync(join(O, id, 'solution.txt'), rows.join('\n') + '\n');
}
