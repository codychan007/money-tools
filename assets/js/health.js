import { mascotSvg, say } from './mascot.js';
import { personaKey, persona } from './persona.js';
import { mountLayout, money, readNum, moneyInput, loadJSON, esc } from './layout.js';
import { healthScores, healthGrade, takeHome } from './finance.js';
import { buildCard, shareCanvas } from './sharecard.js';
import { t, locale } from './i18n.js';
import { saveStep, readJourney, nextCard, stepUrl, hideBottomCta } from './journey.js';

mountLayout();
const $ = id => document.getElementById(id);

// 強積金規則（計到手用；讀唔到就用預設值）
let MPF = { employeeRate: 0.05, employerRate: 0.05, minRelevantIncome: 7100, maxRelevantIncome: 30000 };
try { MPF = (await loadJSON('/data/statutory.json')).mpf; } catch { /* 用預設值 */ }

// 問題清單：type 'money' = 輸入金額；'choice' = 選擇題
const QUESTIONS = [
  { key: 'gross', type: 'money', title: t('每月人工大約幾多？', 'Roughly how much is your monthly salary?'),
    hint: t('未扣強積金，即係合約上嗰個數。', 'Before MPF, the figure on your contract.') },
  { key: 'expenses', type: 'money', title: t('每月生活開支大約幾多？', 'Roughly how much do you spend each month?'),
    hint: t('租金、家用、食飯、交通、娛樂……唔計還債。', 'Rent, family, food, transport, fun… not counting loan repayments.') },
  { key: 'cash', type: 'money', title: t('而家手上有幾多現金存款？', 'How much cash savings do you have now?'),
    hint: t('即係隨時攞得出嚟嘅錢，唔計股票、基金。', 'Money you can get at any time. Not stocks or funds.') },
  { key: 'debt', type: 'money', title: t('每月要還幾多債？', 'How much do you repay on debts each month?'),
    hint: t('卡數、私人貸款、學債、分期……冇就填 0。', 'Credit cards, personal loans, student loans, instalments… enter 0 if none.') },
  { key: 'revolving', type: 'choice', title: t('你有冇卡數未還清、要「碌落去」？', 'Do you carry a credit card balance from month to month?'),
    hint: t('即係唔係每月全數還清。', 'That is, not paying the full statement balance every month.'),
    options: [['no', t('冇，每月都全數還清', 'No, I pay it off in full every month')], ['sometimes', t('間中有', 'Sometimes')], ['yes', t('有，經常都有', 'Yes, often')]] },
  { key: 'saving', type: 'money', title: t('每月實際儲到幾多？', 'How much do you actually save each month?'),
    hint: t('包括轉去儲蓄戶口、定期投資嘅錢。', 'Including transfers to savings and regular investing.') },
  { key: 'medical', type: 'choice', title: t('你有冇醫療保障？', 'Do you have medical cover?'),
    options: [[0, t('完全冇', 'None at all')], [1, t('只有公司醫療', 'Only through my employer')], [2, t('有自己嘅醫療保障', 'Yes, my own medical cover')], [3, t('公司醫療同自己嘅都有', 'Both employer and my own cover')]] },
  { key: 'lifeCI', type: 'choice', title: t('有冇危疾或人壽保障？', 'Do you have critical illness or life cover?'),
    hint: t('萬一有事，有冇錢頂住收入損失或者照顧屋企人。', 'If something happened, would there be money to replace your income or look after your family?'),
    options: [[0, t('冇', 'No')], [1, t('有，但唔肯定夠唔夠', "Yes, but I'm not sure it's enough")], [2, t('有，近兩年檢視過', 'Yes, reviewed in the last two years')]] },
  { key: 'invest', type: 'choice', title: t('除咗強積金，有冇定期投資或者為退休儲錢？', 'Apart from MPF, do you invest or save for retirement regularly?'),
    options: [[0, t('冇', 'No')], [1, t('間中，唔固定', 'Now and then')], [2, t('有，每月定期', 'Yes, every month')]] },
  { key: 'budget', type: 'choice', title: t('你有冇記帳或者做預算嘅習慣？', 'Do you track spending or keep a budget?'),
    options: [[0, t('冇', 'No')], [1, t('間中有', 'Sometimes')], [2, t('有，每月都會睇', 'Yes, I check it every month')]] },
];

const answers = {};
const PLACEHOLDER = {
  gross: t('例如 20,000', 'e.g. 20,000'), expenses: t('例如 12,000', 'e.g. 12,000'), cash: t('例如 30,000', 'e.g. 30,000'),
  debt: t('冇就填 0', '0 if none'), saving: t('例如 3,000', 'e.g. 3,000'),
};
let idx = 0;

// ---------- 即時反應：答完一題，下一題上面由小角色講一句 ----------
function reaction(key) {
  const a = answers, pct = v => `${Math.round(v * 100)}%`;
  const out = (a.expenses || 0) + (a.debt || 0);
  switch (key) {
    case 'gross': return a.income > 0 ? ['ok', t(`扣強積金後，你每月到手大約 ${money(a.income)}。`, `After MPF, you take home about ${money(a.income)} a month.`)] : null;
    case 'expenses': {
      if (!(a.income > 0)) return null;
      const r = (a.expenses || 0) / a.income;
      return [r <= 0.6 ? 'happy' : r <= 0.85 ? 'ok' : 'worried',
        t(`生活開支大約佔你到手人工 ${pct(r)}。`, `Living costs take about ${pct(r)} of your take-home pay.`)];
    }
    case 'cash': {
      if (!(out > 0)) return null;
      const m = (a.cash || 0) / out;
      return [m >= 3 ? 'happy' : m >= 1 ? 'ok' : 'worried',
        t(`你嘅存款大約夠 ${m.toFixed(1)} 個月開支，一般建議係 3 至 6 個月。`, `Your savings cover about ${m.toFixed(1)} months of spending. A common guideline is 3 to 6 months.`)];
    }
    case 'debt': {
      if (!(a.debt > 0)) return ['happy', t('冇債要還，正！', 'No debts to repay. Nice!')];
      if (!(a.income > 0)) return null;
      const r = a.debt / a.income;
      return [r > 0.25 ? 'worried' : 'ok', t(`每月還款大約佔你到手人工 ${pct(r)}。`, `Repayments take about ${pct(r)} of your take-home pay.`)];
    }
    case 'revolving': return a.revolving === 'no' ? ['happy', t('每月全數還清卡數，好習慣！', 'Paying your card in full every month is a great habit!')]
      : a.revolving === 'sometimes' ? ['ok', t('間中碌卡數都要小心，卡數利息通常好高。', 'Even now and then, card interest is usually very high.')]
        : ['worried', t('卡數利息通常好高，越遲還越難還，記住呢點。', 'Card interest is usually very high and harder to clear the longer it runs.')];
    case 'saving': {
      if (!(a.income > 0)) return null;
      const r = (a.saving || 0) / a.income;
      return [r >= 0.2 ? 'happy' : r >= 0.1 ? 'ok' : 'worried', t(`你嘅儲蓄率大約 ${pct(r)}，一般建議係 20%。`, `You save about ${pct(r)} of your pay. A common guideline is 20%.`)];
    }
    default: return null;
  }
}
function showReaction(key) {
  let box = $('q-react');
  if (!box) { box = document.createElement('div'); box.id = 'q-react'; box.setAttribute('aria-live', 'polite'); $('q-title').before(box); }
  // 第 1 題未有答案可以回應：小角色先打個招呼
  const r = key ? reaction(key) : idx === 0 ? ['happy', t('你好！10 條問題，大約 2 分鐘。唔使好準，填個大約數就得。', 'Hi! 10 questions, about 2 minutes. No need to be exact, a rough figure is fine.')] : null;
  box.innerHTML = r ? say(r[0], esc(r[1]), { size: 44, cls: 'pop' }) : '';
}

function renderQ() {
  const q = QUESTIONS[idx];
  $('prog').style.width = `${(idx / QUESTIONS.length) * 100}%`;
  $('q-count').textContent = t(`第 ${idx + 1} / ${QUESTIONS.length} 題`, `Question ${idx + 1} of ${QUESTIONS.length}`);
  $('q-title').textContent = q.title;
  $('q-hint').textContent = q.hint || '';
  $('prev').disabled = idx === 0;
  $('prev').classList.toggle('disabled', idx === 0);
  $('next').textContent = idx === QUESTIONS.length - 1 ? t('睇結果', 'See my score') : t('下一題', 'Next');

  if (q.type === 'money') {
    // 「每月實際儲到幾多」：唔再預先填「收入 − 開支 − 還款」（剩低唔等於真係儲到），只喺提示度講個參考數
    if (q.key === 'saving' && answers.income > 0) {
      const left = Math.max(0, answers.income - (answers.expenses || 0) - (answers.debt || 0));
      $('q-hint').textContent = t(
        `照你頭先答，收入減開支同還款大約剩 ${money(left)}。但剩低唔等於真係儲到，請填你每月實際轉去儲蓄或者定期投資嘅錢；冇就填 0。`,
        `Based on your answers, about ${money(left)} is left after spending and repayments. What is left isn't always saved, so enter what you actually move to savings or regular investing each month; 0 if none.`);
    }
    const v = answers[q.key] ?? '';
    // 連續金額題用返同一個輸入框（唔拆走再整），手機／iPad 鍵盤由頭到尾都唔會收埋
    let inp = $('q-input');
    if (!inp) {
      $('q-body').innerHTML = '<div class="input-money"><input type="text" id="q-input"></div>';
      inp = $('q-input'); moneyInput(inp);
    }
    inp.setAttribute('aria-label', q.title);
    inp.placeholder = PLACEHOLDER[q.key] || '';
    inp.value = v === '' ? '' : Number(v).toLocaleString(locale);
    const sync = () => {
      answers[q.key] = inp.value.trim() ? readNum(inp) : undefined;
      // 月薪（未扣強積金）→ 自己計到手，分數同建議照用到手計
      if (q.key === 'gross') answers.income = answers.gross > 0 ? takeHome(answers.gross, MPF) : undefined;
    };
    inp.oninput = sync;   // 用 on… 屬性：重用輸入框時會覆蓋舊題目嘅處理，唔會疊埋
    inp.onkeydown = e => { if (e.key === 'Enter') next(); };
    sync();
    inp.setAttribute('enterkeyhint', idx === QUESTIONS.length - 1 ? 'done' : 'next');
    // 同一下撳掣入面即刻聚焦：手機／iPad 鍵盤唔會收埋再彈
    inp.focus({ preventScroll: true });
  } else {
    $('q-body').innerHTML = `<div class="options">${q.options.map(([v, label]) =>
      `<button class="option" data-v="${esc(v)}" aria-pressed="${String(answers[q.key]) === String(v)}">${esc(label)}</button>`).join('')}</div>`;
    $('q-body').querySelectorAll('.option').forEach(b => b.addEventListener('click', () => {
      const raw = b.dataset.v;
      answers[q.key] = /^\d+$/.test(raw) ? Number(raw) : raw;
      $('q-body').querySelectorAll('.option').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
      setTimeout(next, 180);   // 揀完自動去下一題
    }));
  }
}

function next() {
  const q = QUESTIONS[idx];
  if (q.type === 'choice' && answers[q.key] === undefined) { $('q-hint').textContent = t('揀一個答案先', 'Please pick an answer first'); return; }
  if (q.type === 'money' && answers[q.key] === undefined) {
    $('q-hint').textContent = t('填個大約數先，唔使好準；冇就填 0。', "Enter a rough figure first. It doesn't need to be exact; enter 0 if none.");
    $('q-input')?.focus();
    return;
  }
  if (idx < QUESTIONS.length - 1) { const k = QUESTIONS[idx].key; idx++; renderQ(); showReaction(k); } else showResult();
}
$('next').addEventListener('click', next);
// 撳「上一題／下一題」時唔好搶走輸入框焦點，鍵盤可以一直留住
['next', 'prev'].forEach(id => $(id).addEventListener('pointerdown', e => { if (document.activeElement?.id === 'q-input') e.preventDefault(); }));
$('prev').addEventListener('click', () => { if (idx > 0) { idx--; renderQ(); showReaction(null); } });
$('restart').addEventListener('click', () => {
  idx = 0; $('result').classList.add('hidden'); $('quiz').classList.remove('hidden'); hideBottomCta(false); renderQ(); showReaction(null);
  $('quiz').scrollIntoView({ behavior: 'smooth' });
});

const DIM_LABELS = {
  cashflow: t('現金流', 'Cash flow'), emergency: t('緊急備用金', 'Emergency fund'), debt: t('負債', 'Debt'),
  protection: t('基本保障', 'Protection'), habits: t('增值習慣', 'Money habits'),
};
const CHEER = {
  good: ['做得好！你已經行緊喺好多人前面，繼續保持呢個節奏就得。', "Nicely done! You're already ahead of a lot of people. Just keep this rhythm going."],
  ok: ['底子唔錯㗎！執好下面一兩樣，分數好快會再升。', 'Solid foundations! Fix one or two things below and your score will climb fast.'],
  warn: ['唔使灰心，大部分人都係由呢度開始。下面 3 個改善位，揀一樣先做就得。', "Don't be discouraged, most people start right here. Pick just one of the 3 fixes below to begin."],
  bad: ['分數低唔係判決書，而係一張地圖，起碼你而家知道由邊度開始。', "A low score isn't a verdict, it's a map. At least now you know where to start."],
};
const GRADE_EN = { good: 'In good shape', ok: 'Not bad, room to improve', warn: 'Room for improvement', bad: 'Worth a closer look' };
let lastResult;

// 建議文字要中英兩個版本都儲：總結頁按頁面語言揀（唔好喺英文頁做完，中文總結頁出英文）
let FORCE_LANG = null;
const tt = (zh, en) => FORCE_LANG ? (FORCE_LANG === 'en' ? en : zh) : t(zh, en);
function tipsIn(lang, r, a) { FORCE_LANG = lang; try { return tipsFor(r, a); } finally { FORCE_LANG = null; } }

function tipsFor(r, a) {
  const outflow = (a.expenses || 0) + (a.debt || 0);
  const sr = (r.saveRate * 100).toFixed(0);
  const T = {
    cashflow: r.saveRate < 0.1
      ? tt(`你而家儲蓄率大約 ${sr}%。試下出糧當日先自動轉走收入嘅 10%（約 ${money(a.income * 0.1)}）去另一個戶口，剩低先使——「先儲後使」比「使剩先儲」易得多。`,
        `You save about ${sr}% of your income. Try moving 10% (about ${money(a.income * 0.1)}) to a separate account on payday, then spend what's left. Saving first is much easier than saving what's left over.`)
      : r.saveRate < 0.2
        ? tt(`儲蓄率約 ${sr}%，唔錯！下一步可以試下每次加人工，將加幅一半自動撥去儲蓄，慢慢推到 20%。`,
          `You save about ${sr}%. Nice! Next, each time you get a raise, send half of it straight to savings and work up to 20%.`)
        : tt(`儲蓄率約 ${sr}%，已經達到一般建議嘅 20%，做得好！繼續保持，並定期檢視儲落嚟嘅錢係咪用喺你嘅目標上。`,
          `You save about ${sr}%, at or above the common 20% guideline. Well done! Keep it up, and check now and then that the money is going towards your goals.`),
    emergency: r.efMonths >= 6
      ? tt(`你嘅備用金大約夠 ${r.efMonths.toFixed(1)} 個月開支，已經達到一般建議嘅 6 個月，做得好！記得收入或開支有變時再檢視一次。`,
        `Your emergency fund covers about ${r.efMonths.toFixed(1)} months of spending, meeting the common 6-month guideline. Review it whenever your income or spending changes.`)
      : tt(`你嘅備用金大約夠 ${r.efMonths.toFixed(1)} 個月開支。一般建議儲到 3–6 個月（約 ${money(outflow * 3)}–${money(outflow * 6)}），放喺隨時攞得到嘅地方，先再諗投資。`,
        `Your emergency fund covers about ${r.efMonths.toFixed(1)} months of spending. A common guideline is 3–6 months (about ${money(outflow * 3)}–${money(outflow * 6)}) kept somewhere easy to reach, before you think about investing.`),
    debt: a.revolving === 'yes' || a.revolving === 'sometimes'
      ? tt('卡數利息通常好高，只還最低還款額會越滾越大。先集中還清循環卡數，係最穩陣嘅「回報」。',
        'Credit card interest is usually very high, and paying only the minimum lets it snowball. Clearing that balance first is the safest "return" you can get.')
      : (a.debt || 0) > 0
        ? tt(`每月還款佔收入約 ${(r.dti * 100).toFixed(0)}%。可以列出所有債務，優先還利息最高嗰筆，同時避免再開新分期。`,
          `Repayments take about ${(r.dti * 100).toFixed(0)}% of your income. List all your debts, pay off the highest-interest one first, and avoid new instalment plans.`)
        : tt('冇債務、卡數又每月清還，做得好！繼續保持，借錢前先諗清楚還款能力。',
          'No debts and your card is paid off every month. Well done! Before borrowing, make sure you can comfortably repay.'),
    protection: r.dims.protection >= 100
      ? tt('你已經有醫療同危疾／人壽保障。建議每一兩年，或者人生有大轉變（例如結婚、生仔、轉工）時，檢視一次保障範圍同金額。',
        'You already have medical and critical illness or life cover. Review it every year or two, or after big life changes like marriage, a new baby or a new job.')
      : a.medical >= 2
        ? tt('醫療保障你已經有，下一步可以睇下危疾或者人壽保障夠唔夠：萬一有事，有冇錢頂住收入損失同照顧屋企人。',
          'You already have your own medical cover. Next, check whether your critical illness or life cover is enough to replace lost income and look after your family if something happens.')
      : a.medical === 1
        ? tt('只靠公司醫療嘅話，轉工、失業或者退休後就可能出現保障空檔。可以先了解下自己而家嘅保障範圍同上限，睇下有冇缺口。',
          'If you rely only on employer medical cover, there can be a gap when you change jobs, lose your job or retire. Start by checking what your current cover includes and its limits.')
        : tt('萬一生病或者意外，醫療開支同收入損失可以好快食晒積蓄。值得花少少時間了解下自己需要邊類基本保障、預算大約幾多。',
          'An illness or accident can eat through savings quickly through medical bills and lost income. It is worth taking a little time to understand what basic cover you need and roughly what it costs.'),
    habits: a.budget < 2
      ? tt('試下用一個月時間記低每筆開支（用手機 app 或者 Excel 都得），好多人記完先發現錢原來係咁走甩。',
        'Try writing down every expense for one month (an app or a spreadsheet is fine). Many people only then see where the money goes.')
      : a.invest < 2
        ? tt('除咗強積金，可以了解下點樣為長遠目標定期儲蓄或投資，例如用「目標計算機」計下要每月放幾多。',
          'Beyond MPF, look into saving or investing regularly for long-term goals. The goal planner shows how much you would need each month.')
        : tt('你有記帳又有定期為長遠目標儲錢，習慣好好！可以用「目標計算機」睇下而家嘅步速，幾時可以達到目標。',
          'You track spending and save regularly for long-term goals. Great habits! Use the goal planner to see when your current pace gets you there.'),
  };
  return Object.entries(r.dims).sort((x, y) => x[1] - y[1]).slice(0, 3).map(([k]) => ({ k, text: T[k] }));
}

function nextStepHtml(r, a) {
  const sr = Math.round(r.saveRate * 100);
  const yearGap = a.income > 0 && r.saveRate < 0.2 ? money((0.2 - r.saveRate) * a.income * 12) : null;
  const title = yearGap
    ? t(`你每月儲收入嘅 ${sr}%。如果做到 20%，一年會多儲 ${yearGap}。`, `You save ${sr}% of your income. At 20%, you would save ${yearGap} more a year.`)
    : t(`你每月儲收入嘅 ${sr}%。咁你份人工，最理想點樣分？`, `You save ${sr}% of your income. So what is the best way to split your pay?`);
  return nextCard({
    eyebrow: t('第 1 步完成・下一步 2 / 3', 'Step 1 done · Next: step 2 of 3'),
    title,
    body: t('扣埋強積金，你實際到手幾多？', 'After MPF, how much do you actually take home?'),
    unlock: t('第 2 步會用你填過嘅人工預先填好，再幫你分「必要／享受／儲蓄」，計清楚每月應該儲幾多。',
      'Step 2 is pre-filled with your pay, and splits it into needs, wants and savings so you know how much to save each month.'),
    href: stepUrl('salary'),
    button: t('去第 2 步：月薪分配 →', 'Go to step 2: Salary split →'),
  });
}

let radar;
function showResult({ restore = false } = {}) {
  const r = healthScores(answers);
  const g = healthGrade(r.total);
  const label = t(g.label, GRADE_EN[g.tone]);
  lastResult = { r, g, label };
  // 出分數時，按等級講一句打氣說話（似朋友咁講）
  const note = $('grade-note');
  if (note) { note.textContent = t(...(CHEER[g.tone] || CHEER.ok)); note.hidden = false; }
  $('prog').style.width = '100%';
  $('quiz').classList.add('hidden');
  $('result').classList.remove('hidden');
  $('total').textContent = `${r.total} / 100`;
  $('total').className = `big-result grade-${g.tone}`;
  const pk = personaKey(r, answers), P = persona(pk);
  lastResult.persona = P;
  const pBox = $('persona');
  if (pBox) pBox.innerHTML = `<section class="persona-card" style="--p-color:${P.color}">
      ${mascotSvg(P.mood, { size: 84 })}
      <div><div class="p-kicker">${esc(t('你嘅理財性格', 'Your money type'))}</div>
      <h2>${esc(P.name)}</h2><p>${esc(P.desc)}</p>
      <p class="p-next"><b>${esc(t('下一步：', 'Next: '))}</b>${esc(P.next)}</p>
      <p class="muted p-how"><a href="#faq" id="persona-how-link">${esc(t('點樣分類？', 'How is this decided?'))}</a></p></div>
    </section>`;
  $('grade').textContent = label;
  $('bars').innerHTML = Object.entries(r.dims).map(([k, v]) => {
    const width = Math.max(0, Math.min(100, Number(v) || 0));
    return `<div class="bar-row"><span>${esc(DIM_LABELS[k] || '')}</span><div class="progress"><i style="width:${width}%"></i></div><b class="num">${Math.round(width)}</b></div>`;
  }).join('');
  const tips = tipsFor(r, answers);
  $('tips').innerHTML = tips.map(x => `<li><b>${esc(DIM_LABELS[x.k] || '')}${esc(t('：', ': '))}</b>${esc(x.text)}</li>`).join('');
  const saved = {
    total: r.total, tone: g.tone, dims: r.dims, saveRate: r.saveRate, efMonths: r.efMonths,
    income: answers.income || 0, expenses: answers.expenses || 0, cash: answers.cash || 0, saving: answers.saving || 0,
    weakest: tips[0]?.k, weakestTip: tipsIn('zh', r, answers)[0]?.text, weakestTipEn: tipsIn('en', r, answers)[0]?.text,
    gross: answers.gross || 0, persona: pk,
    answers: { ...answers },   // 入返嚟可以直接顯示返結果；撳「重新做一次」會用返呢啲答案預先填好
  };
  saveStep('health', saved);
  // 第 1 步做完唔好咁快叫人 WhatsApp：「WhatsApp 我」卡只喺做晒 3 步嘅總結頁先出
  $('next-step').innerHTML = nextStepHtml(r, answers);

  if (window.Chart) {
    const data = {
      labels: Object.keys(r.dims).map(k => DIM_LABELS[k]),
      datasets: [{ data: Object.values(r.dims).map(Math.round), backgroundColor: 'rgba(181,54,31,.16)', borderColor: '#B5361F', pointBackgroundColor: '#B5361F', borderWidth: 2 }],
    };
    if (radar) { radar.data = data; radar.update(); }
    else radar = new Chart($('radar'), {
      type: 'radar', data,
      options: {
        responsive: true, maintainAspectRatio: false, animation: false,
        plugins: { legend: { display: false } },
        scales: { r: { min: 0, max: 100, ticks: { stepSize: 25, display: false }, grid: { color: '#D6C9AF' }, angleLines: { color: '#D6C9AF' },
          pointLabels: { font: { size: 13 }, color: '#231F1C' } } },
      },
    });
  }
  if (!restore) $('result').scrollIntoView({ behavior: 'smooth' });
}

// ---------- 分享卡（只顯示分數）----------
$('share-btn').addEventListener('click', () => {
  if (!lastResult) return;
  const { r, label } = lastResult;
  const cv = buildCard({
    kicker: t('理財健康檢查', 'Money health check'),
    title: t('我嘅理財健康分數係……', 'My money health score is…'),
    persona: $('show-persona')?.checked ? lastResult.persona : null,   // 訪客自己剔先放
    big: `${r.total}`, bigSub: t(`滿分 100・${label}`, `out of 100 · ${label}`),
    draw(ctx, box, { C, FONT }) {
      // 雷達圖
      const keys = Object.keys(r.dims), N = keys.length;
      // 雷達圖同下面 5 條分項要全部收喺白卡入面（白卡底 ≈ box.y + 710），唔好壓到頁尾
      const cx = box.x + box.w / 2, cy = box.y + 190, R = 160;
      const pt = (i, s) => { const a = -Math.PI / 2 + i * 2 * Math.PI / N; return [cx + Math.cos(a) * R * s, cy + Math.sin(a) * R * s]; };
      ctx.strokeStyle = C.line; ctx.lineWidth = 2;
      [0.25, 0.5, 0.75, 1].forEach(s => { ctx.beginPath(); keys.forEach((_, i) => { const [x, y] = pt(i, s); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }); ctx.closePath(); ctx.stroke(); });
      ctx.beginPath(); keys.forEach((k, i) => { const [x, y] = pt(i, Math.max(0.03, r.dims[k] / 100)); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }); ctx.closePath();
      ctx.fillStyle = 'rgba(181,54,31,.18)'; ctx.fill(); ctx.strokeStyle = C.shu; ctx.lineWidth = 5; ctx.stroke();
      ctx.font = `600 30px ${FONT}`; ctx.fillStyle = C.ink; ctx.textAlign = 'center';
      // 標籤：左右兩邊靠外對齊（唔好居中），頂部向上、底部向下，免得壓住五角形
      keys.forEach((k, i) => {
        const a = -Math.PI / 2 + i * 2 * Math.PI / N, dx = Math.cos(a), dy = Math.sin(a);
        const [x, y] = pt(i, 1.12);
        ctx.textAlign = Math.abs(dx) < 0.35 ? 'center' : dx > 0 ? 'left' : 'right';
        ctx.fillText(DIM_LABELS[k], x + dx * 6, y + (dy < -0.5 ? -8 : dy > 0.5 ? 34 : 11));
      });
      ctx.textAlign = 'center';
      // 分項：按分數由高到低排，一眼睇到強項同弱項
      let y = cy + R + 100;
      ctx.font = `600 32px ${FONT}`;
      [...keys].sort((a, b) => r.dims[b] - r.dims[a]).forEach(k => {
        ctx.textAlign = 'left'; ctx.fillStyle = C.ink2; ctx.fillText(DIM_LABELS[k], box.x, y);
        ctx.fillStyle = C.paper2; ctx.fillRect(box.x + 290, y - 24, box.w - 400, 20);
        ctx.fillStyle = C.matcha; ctx.fillRect(box.x + 290, y - 24, (box.w - 400) * r.dims[k] / 100, 20);
        ctx.textAlign = 'right'; ctx.fillStyle = C.ink; ctx.fillText(String(Math.round(r.dims[k])), box.x + box.w, y);
        y += 52;
      });
      ctx.textAlign = 'left';
    },
  });
  shareCanvas(cv, 'my-money-health.png', $('share-preview'));
});

// 「點樣分類？」：打開理財性格分類說明
document.addEventListener('click', e => {
  if (!e.target.closest('#persona-how-link')) return;
  // 常見問題第 2 條：理財性格點樣分類
  const d = document.querySelectorAll('details.faq')[1];
  if (!d) return;
  e.preventDefault(); d.open = true; d.scrollIntoView({ behavior: 'smooth', block: 'start' });
});

// 「點樣評分？」：打開常見問題第一條（理財健康分數係點計），再捲過去
document.getElementById('score-how-link')?.addEventListener('click', e => {
  const faq = document.querySelector('details.faq');
  if (!faq) return;
  e.preventDefault();
  faq.open = true;
  faq.scrollIntoView({ behavior: 'smooth', block: 'start' });
});

// 做過第 1 步：直接顯示上次嘅結果（想改可以撳「重新做一次」）
const prev = readJourney().health;
if (prev?.answers) {
  Object.assign(answers, prev.answers);
  idx = QUESTIONS.length - 1;
  showResult({ restore: true });
} else { renderQ(); showReaction(null); }
