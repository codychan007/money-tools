// ============================================================
// 理財性格：用第 1 步健康檢查嘅結果分 6 類（2026-12 Cody 同意）
// 由上至下逐條睇，符合第一條就係嗰類：
//   1. 卡數纏身型：經常有卡數碌落去，或者每月還款佔收入超過 25%
//   2. 穩陣全能型：總分 80 或以上
//   3. 月光族型：儲蓄率少過 10%
//   4. 保障先行型：有自己嘅醫療保障加危疾／人壽（基本保障 75 分或以上），但備用金少過 3 個月
//   5. 松鼠儲錢型：儲蓄率 20% 或以上，而且備用金有 3 個月或以上
//   6. 起步中型：其他情況
// 只係一般分類，唔涉及任何產品
// ============================================================
import { t } from './i18n.js';

export const PERSONAS = {
  debt: { mood: 'worried', color: 'var(--persona-debt)',
    name: ['卡數纏身型', 'Debt-juggler'],
    desc: ['每月有唔少錢用嚟還債，利息靜靜雞食緊你嘅人工。', 'A good chunk of each month goes to repayments, and interest is quietly eating your pay.'],
    next: ['先集中還清利息最高嗰筆，尤其係循環卡數，停止再開新分期。', 'Clear the highest-interest debt first, especially a revolving card balance, and stop opening new instalment plans.'] },
  allround: { mood: 'happy', color: 'var(--persona-allround)',
    name: ['穩陣全能型', 'All-rounder'],
    desc: ['儲蓄、備用金、保障、習慣都照顧到，底子好穩。', 'Savings, emergency fund, cover and habits are all in place. Very solid foundations.'],
    next: ['定期檢視就得：人工、家庭有變時，睇下目標同保障仲夾唔夾。', 'Just review now and then: when your pay or family changes, check your goals and cover still fit.'] },
  moonlight: { mood: 'worried', color: 'var(--persona-moonlight)',
    name: ['月光族型', 'Payday-to-payday'],
    desc: ['人工一出好快就用得七七八八，月尾所剩無幾。', 'Your pay is mostly gone soon after payday, with little left by month end.'],
    next: ['出糧當日先自動轉走 10% 去另一個戶口，剩低先使。', 'On payday, move 10% to a separate account first, then spend what is left.'] },
  shield: { mood: 'ok', color: 'var(--persona-shield)',
    name: ['保障先行型', 'Cover-first'],
    desc: ['你已經有基本保障，但手頭嘅現金備用金未夠 3 個月開支。', 'You have basic cover, but your cash emergency fund is under 3 months of spending.'],
    next: ['下一步集中儲備用金，目標先儲夠 3 個月開支，放喺隨時攞得到嘅地方。', 'Next, focus on the emergency fund: aim for 3 months of spending, somewhere easy to reach.'] },
  squirrel: { mood: 'happy', color: 'var(--persona-squirrel)',
    name: ['松鼠儲錢型', 'Squirrel saver'],
    desc: ['好識儲錢，備用金亦有，係好多人羨慕嘅習慣。', 'You save well and have an emergency fund. A habit many people envy.'],
    next: ['可以諗下點樣令儲落嚟嘅錢為長遠目標做嘢，同埋睇下保障有冇缺口。', 'Think about putting your savings to work for long-term goals, and check your cover for gaps.'] },
  starter: { mood: 'ok', color: 'var(--persona-starter)',
    name: ['起步中型', 'Getting started'],
    desc: ['有啲地方做緊，有啲未開始，正正係改善得最快嘅階段。', 'Some things are under way and some are not started yet, which is when progress comes fastest.'],
    next: ['由分數最低嗰個範疇開始，一次改一樣就夠。', 'Start with your lowest-scoring area and change one thing at a time.'] },
};

/** r = healthScores() 結果，a = 答案 */
export function personaKey(r, a = {}) {
  if (a.revolving === 'yes' || (r.dti || 0) > 0.25) return 'debt';
  if (r.total >= 80) return 'allround';
  if (r.saveRate < 0.1) return 'moonlight';
  if ((r.dims?.protection || 0) >= 75 && r.efMonths < 3) return 'shield';
  if (r.saveRate >= 0.2 && r.efMonths >= 3) return 'squirrel';
  return 'starter';
}

/** 揀返而家語言嘅文字 */
export function persona(key) {
  const p = PERSONAS[key] || PERSONAS.starter;
  return { key, mood: p.mood, color: p.color, name: t(...p.name), desc: t(...p.desc), next: t(...p.next) };
}
