// ============================================================
// 網站 8-bit 小角色（2026-12 Cody 揀咗 B：像素風打工仔，冇名）
// mascotSvg(mood)：網頁用；drawMascot(ctx, …)：分享圖 canvas 用；say(mood, html)：角色＋對話框
// mood：happy（做得好）、ok（提提你）、worried（要留意）
// ============================================================

const ROWS = [
  '....HHHHHH....',
  '...HHHHHHHH...',
  '..HHSSSSSSHH..',
  '..HSSSSSSSSH..',
  '..SSESSSSESS..',
  '..SSSSSSSSSS..',
  '..SSSSSSSSSS..',
  '...SSSSSSSS...',
  '....WWRRWW....',
  '..BBWWRRWWBB..',
  '.BBBBWRRWBBBB.',
  '.SBBBBRRBBBBS.',
  '..BBBBBBBBBB..',
  '..KKKK..KKKK..',
];
const COL = { H: '#2B2420', S: '#F6D9B8', E: '#231F1C', W: '#FFFFFF', R: '#B5361F', B: '#3B3F5C', K: '#231F1C' };
const BLUSH = 'rgba(181,54,31,.45)', SWEAT = '#8BB8D6', INK = '#231F1C', SHU = '#B5361F';

/** 每粒像素：[x, y, w, h, 顏色]，單位係格（1 格 = 1） */
function pixels(mood) {
  const out = [];
  ROWS.forEach((r, y) => [...r].forEach((ch, x) => { if (COL[ch]) out.push([x, y, 1, 1, COL[ch]]); }));
  const my = 6, mx = 5;
  if (mood === 'happy') {
    // 眼變彎：用膚色蓋住眼，再畫一條橫線
    out.push([3, 4, 1, 1, COL.S], [9, 4, 1, 1, COL.S], [3, 4.4, 1, 0.4, INK], [9, 4.4, 1, 0.4, INK]);
    out.push([mx, my, 4, 1, SHU], [mx + 1, my + 1, 2, 0.5, SHU], [2, 5, 1, 0.5, BLUSH], [11, 5, 1, 0.5, BLUSH]);
  } else if (mood === 'ok') {
    out.push([mx + 0.5, my + 0.25, 3, 0.5, INK]);
  } else {
    out.push([mx + 1, my, 2, 0.5, INK], [mx, my + 0.5, 1, 0.5, INK], [mx + 3, my + 0.5, 1, 0.5, INK]);
    out.push([2.5, 3.2, 1.5, 0.4, INK], [8, 3.2, 1.5, 0.4, INK], [12, 2, 0.8, 1.6, SWEAT]);
  }
  return out;
}

/** 網頁用嘅 SVG；label 留空 = 純裝飾（螢幕閱讀器唔讀） */
export function mascotSvg(mood = 'ok', { size = 64, label = '' } = {}) {
  const rects = pixels(mood).map(([x, y, w, h, c]) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}"/>`).join('');
  const a11y = label ? `role="img" aria-label="${label}"` : 'aria-hidden="true"';
  return `<svg class="mascot" width="${size}" height="${size}" viewBox="0 0 14 14" shape-rendering="crispEdges" xmlns="http://www.w3.org/2000/svg" ${a11y}>${rects}</svg>`;
}

/** 分享圖 canvas 用：(x, y) 係左上角，px = 每格幾多 pixel */
export function drawMascot(ctx, x, y, px, mood = 'ok') {
  pixels(mood).forEach(([gx, gy, w, h, c]) => { ctx.fillStyle = c; ctx.fillRect(x + gx * px, y + gy * px, w * px, h * px); });
}

/** 角色＋對話框；html 要先 esc 好 */
export function say(mood, html, { size = 56, cls = '' } = {}) {
  return `<div class="mascot-say ${cls}">${mascotSvg(mood, { size })}<div class="say">${html}</div></div>`;
}
