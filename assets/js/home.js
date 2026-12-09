// 首頁：按訪客嘅理財體檢進度，改主按鈕（開始／繼續／睇總結）
import { mountLayout } from './layout.js';
import { t, P } from './i18n.js';
import { say } from './mascot.js';
import { readJourney, doneCount, nextStep, stepName, stepUrl } from './journey.js';

mountLayout();
const j = readJourney();
const n = doneCount(j);
const btn = document.getElementById('start-btn');
const note = document.getElementById('start-note');
if (btn && n > 0) {
  const s = nextStep(j);
  if (s) {
    btn.textContent = t(`繼續第 ${n + 1} 步：${stepName(s)} →`, `Continue with step ${n + 1}: ${stepName(s)} →`);
    btn.href = stepUrl(s);
    if (note) note.textContent = t(`你已完成 ${n} / 3 步，上次嘅結果仲喺你部機度。`, `You've done ${n} of 3 steps. Your earlier results are still on this device.`);
  } else {
    document.getElementById('gains')?.setAttribute('hidden', '');   // 做晒 3 步，唔使再講「做完會有咩」
    document.getElementById('after-steps')?.removeAttribute('hidden');   // 做晒先喺首頁出「計完之後，仲可以睇」
    btn.textContent = t('睇我嘅理財體檢總結 →', 'See my check-up summary →');
    btn.href = `${P}/checkup/`;
    if (note) note.textContent = t('3 步已經做晒。可以隨時返嚟睇總結，或者重新做一次。', "You've finished all 3 steps. Come back to the summary any time, or redo a step.");
  }
}

// ---------- 10 秒小問題：未開始體檢嘅訪客先見到；玩完自然帶去第 1 步 ----------
const mq = document.getElementById('mini-quiz');
if (mq && n === 0) {
  mq.className = 'mini-quiz';
  mq.innerHTML = `<div class="mq-kicker">${t('10 秒小測驗', '10-second quiz')}</div>
    ${say('ok', t('你估：備用金一般建議要夠撐幾多個月開支？', 'Guess: how many months of spending should an emergency fund cover?'), { size: 48 })}
    <div class="mq-row"><span class="mq-val" id="mq-val"></span>
      <button type="button" class="btn secondary" id="mq-go">${t('揭曉答案', 'Reveal')}</button></div>
    <input type="range" id="mq-range" min="0" max="12" step="1" value="1" aria-label="${t('你估幾多個月', 'Your guess in months')}">
    <div class="mq-answer" id="mq-answer" aria-live="polite"></div>`;
  const range = document.getElementById('mq-range'), val = document.getElementById('mq-val');
  const show = () => { val.textContent = t(`${range.value} 個月`, `${range.value} month${range.value === '1' ? '' : 's'}`); };
  range.addEventListener('input', show); show();
  document.getElementById('mq-go').addEventListener('click', () => {
    const g = Number(range.value), hit = g >= 3 && g <= 6;
    document.getElementById('mq-answer').innerHTML = say(hit ? 'happy' : 'ok', t(
      `一般建議係 <b>3 至 6 個月</b>開支。你估 ${g} 個月，${hit ? '估得啱！' : '同建議有啲距離。'}咁你自己而家夠幾多個月？做第 1 步，2 分鐘就知。`,
      `The common guideline is <b>3 to 6 months</b> of spending. You guessed ${g}, ${hit ? 'spot on!' : 'a little off.'} So how many months do you have? Step 1 tells you in 2 minutes.`), { size: 48, cls: 'pop' });
    btn?.classList.add('pulse');
  });
}
