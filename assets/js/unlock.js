// ============================================================
// 理財體檢「過關」動畫：每一關第一次完成就記低，去到下一頁先彈開鎖卡。
// 健康檢查 → 月薪分配頁播「第 1 關」；月薪分配 → 目標計算頁播「第 2 關」；
// 目標計算 → 總結頁播「3 關全部過關」。彈出後自己消失。
// 3 關全部完成：加彩紙。只係裝飾，唔會擋住任何嘢；撳一下即刻收埋。
// 同一個瀏覽器每關只播一次（hkmc-unlock-seen）。
// 唔好喺完成嗰頁彈：月薪頁一改數字就 saveStep，舊邏輯再等約 1 秒冇輸入就播，
// 所以未撳去目標計算、停喺第 2 步結果頁都會彈出。
// ============================================================
import { t } from './i18n.js';
import { esc } from './esc.js';

const SEEN = 'hkmc-unlock-seen', PENDING = 'hkmc-unlock-pending';
const ORDER = ['health', 'salary', 'goal'];
const NEXT = { health: 'salary', salary: 'goal', goal: 'checkup' };
const NAMES = { salary: ['月薪分配', 'Salary split'], goal: ['目標計算', 'Goal planner'] };
const IDLE_MS = 1000, SHOW_MS = 3500;   // 多咗一句打氣說話，留多 1 秒睇

const get = k => { try { return JSON.parse(localStorage.getItem(k)) || []; } catch { return []; } };
const set = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* 唔俾儲存就算 */ } };
const pageKey = () => location.pathname.split('/').filter(Boolean).pop() || '';
const dueHere = (pending = get(PENDING)) => pending.filter(step => NEXT[step] === pageKey());

let timer = null, lastInput = 0;
document.addEventListener('input', () => { lastInput = Date.now(); }, true);

/** saveStep 第一次完成某關時叫：只記低，等去到下一頁先播 */
export function queueUnlock(step) {
  if (get(SEEN).includes(step) || !NEXT[step]) return;
  const p = get(PENDING); if (!p.includes(step)) set(PENDING, [...p, step]);
}

/** 頁面載入時叫：而家呢頁係邊關嘅下一頁，就播邊關 */
export function showPendingUnlock() { if (dueHere().length) schedule(600); }

function schedule(delay = IDLE_MS) {
  clearTimeout(timer);
  timer = setTimeout(() => {
    const idle = Date.now() - lastInput;
    if (idle < IDLE_MS) return schedule(IDLE_MS - idle);
    play();
  }, delay);
}

function play() {
  const pending = get(PENDING);
  const ready = dueHere(pending);
  if (!ready.length) return;
  // 只播「下一頁就係呢度」嗰關。未到站嘅其他 pending 留低。
  const step = ORDER.filter(s => ready.includes(s)).pop();
  const n = ORDER.indexOf(step) + 1, last = n === 3;
  const title = last ? t('3 關全部過關！', 'All 3 levels cleared!') : t(`第 ${n} 關過關！`, `Level ${n} cleared!`);
  const sub = last
    ? t('已解鎖：你嘅理財體檢總結', 'Unlocked: your check-up summary')
    : t(`已解鎖：第 ${n + 1} 關・${NAMES[ORDER[n]][0]}`, `Unlocked: Level ${n + 1} · ${NAMES[ORDER[n]][1]}`);

  // 每關一句打氣說話
  const CHEERS = [
    ['肯面對數字，已經係最難嗰步。', 'Facing the numbers is the hardest step, and you just did it.'],
    ['錢點分你有計劃，唔再係月尾先知。', 'Now your pay has a plan, not a month-end surprise.'],
    ['目標有咗時間表，就唔再只係諗吓。', "With a timeline, your goal is no longer just a wish."],
  ];
  const cheer = t(...CHEERS[n - 1]);
  document.querySelector('.unlock-pop')?.remove();
  const el = document.createElement('div');
  el.className = 'unlock-pop' + (last ? ' final' : '');
  el.setAttribute('role', 'status');
  // 彈出內容組好先記「睇過」。組 HTML 途中出錯就留低 pending，下一頁可以再播。
  el.innerHTML = `<div class="unlock-card">
      <svg class="unlock-lock" viewBox="0 0 64 72" aria-hidden="true">
        <path class="shackle" d="M18 32 V22 a14 14 0 0 1 28 0 V32" fill="none" stroke="currentColor" stroke-width="6" stroke-linecap="round"/>
        <rect x="8" y="30" width="48" height="38" rx="7" fill="currentColor"/>
        <circle cx="32" cy="46" r="5" fill="var(--card)"/><rect x="29.5" y="48" width="5" height="10" rx="2" fill="var(--card)"/>
      </svg>
      <div class="unlock-title">${esc(title)}</div>
      <div class="unlock-cheer">${esc(cheer)}</div>
      <div class="unlock-sub">${esc(sub)}</div>
    </div>`;
  set(PENDING, pending.filter(s => s !== step));
  set(SEEN, [...new Set([...get(SEEN), step])]);
  document.body.appendChild(el);
  requestAnimationFrame(() => el.classList.add('show'));
  if (last) confetti(el);
  chime(last);

  const close = () => { el.classList.remove('show'); setTimeout(() => el.remove(), 300); document.removeEventListener('keydown', onEsc); };
  // 唔好命名做 esc：會覆蓋頂部 import 嘅 HTML 跳脫函數，彈出卡一組就 ReferenceError。
  const onEsc = e => { if (e.key === 'Escape') close(); };
  el.addEventListener('click', close);
  document.addEventListener('keydown', onEsc);
  setTimeout(close, SHOW_MS);
}

function confetti(host) {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const c = document.createElement('canvas'); c.className = 'unlock-confetti';
  host.appendChild(c);
  const dpr = Math.min(devicePixelRatio || 1, 2), W = innerWidth, H = innerHeight;
  c.width = W * dpr; c.height = H * dpr;
  const g = c.getContext('2d'); g.scale(dpr, dpr);
  const cols = ['#B5361F', '#B98327', '#4F6B3A', '#231F1C', '#F4E6C6'];
  const bits = Array.from({ length: 110 }, () => ({
    x: W / 2 + (Math.random() - .5) * 60, y: H * .42,
    vx: (Math.random() - .5) * 12, vy: -Math.random() * 13 - 4,
    w: 6 + Math.random() * 6, h: 4 + Math.random() * 4,
    r: Math.random() * 6, vr: (Math.random() - .5) * .4, col: cols[Math.random() * cols.length | 0],
  }));
  const t0 = performance.now();
  (function frame(now) {
    const k = (now - t0) / 1000; if (k > 2.5 || !c.isConnected) return;
    g.clearRect(0, 0, W, H); g.globalAlpha = Math.min(1, (2.5 - k) * 2);
    for (const b of bits) {
      b.vy += .38; b.vx *= .99; b.x += b.vx; b.y += b.vy; b.r += b.vr;
      g.save(); g.translate(b.x, b.y); g.rotate(b.r); g.fillStyle = b.col; g.fillRect(-b.w / 2, -b.h / 2, b.w, b.h); g.restore();
    }
    requestAnimationFrame(frame);
  })(t0);
}

// ------------------------------------------------------------
// 聲效：用瀏覽器即時合成（唔使聲效檔，唔佔容量），細聲、短。
// 第 1、2 關：「叮叮」兩聲；第 3 關：四個音嘅過關小調。
// 訪客未同頁面互動過（例如補播上一頁嘅動畫）瀏覽器唔俾出聲，就靜靜雞略過。
// ------------------------------------------------------------
let ac = null;
function chime(final) {
  try {
    ac = ac || new (window.AudioContext || window.webkitAudioContext)();
    if (ac.state !== 'running') ac.resume();
    // resume 要少少時間；唔得就算
    setTimeout(() => { if (ac.state === 'running') notes(final); }, 30);
  } catch { /* 唔支援就算 */ }
}

function notes(final) {
  const t0 = ac.currentTime + .02;
  // C 大調：E6 G6；最後一關 C5 E5 G5 C6
  const seq = final ? [[523.25, 0], [659.25, .11], [783.99, .22], [1046.5, .34, .7]]
                    : [[1318.5, 0], [1568.0, .12, .5]];
  const master = ac.createGain(); master.gain.value = .12; master.connect(ac.destination);
  for (const [f, at, len = .28] of seq) {
    for (const [mult, vol, type] of [[1, 1, 'triangle'], [2, .25, 'sine']]) {
      const o = ac.createOscillator(), g = ac.createGain();
      o.type = type; o.frequency.value = f * mult;
      g.gain.setValueAtTime(0, t0 + at);
      g.gain.linearRampToValueAtTime(vol, t0 + at + .01);
      g.gain.exponentialRampToValueAtTime(.0001, t0 + at + len);
      o.connect(g).connect(master);
      o.start(t0 + at); o.stop(t0 + at + len + .05);
    }
  }
}
